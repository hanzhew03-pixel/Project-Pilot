"""Controlled diagnostic maneuvers. Synthetic records cannot enter the real gate."""
from dataclasses import replace
from math import atan2, degrees, dist, isfinite
import json

from tools.motion_gate import REQUIRED, trial_score
from tools.pilot_sim import Action, Course, DT
from tools.roof_drill import PROFILES
from tools.urban_arena import Arena, Trial

FLOOR = ((-500,-500,-40), (2500,500,0))
WALL = ((-100,12,0), (1800,40,400))
BLOCK = ((112,-500,0), (160,500,400))


def maneuver(skill, physics, *, scene=None, indexed=True):
    if skill not in REQUIRED:
        raise ValueError("unknown maneuver")
    wall = skill in ("wall_run", "wall_kick")
    height = {"freefall": 150, "air_turn": 200}.get(skill, 100 if wall else 0)
    extras = (WALL,) if wall else (BLOCK,) if skill == "collision" else ()
    spatial=None
    x=y=0
    boxes=(FLOOR,)+extras
    if scene is not None:
        # South facade of b21, west wall of b11, and the open service lane.
        x,y=((1250,-201) if wall else (217,-475) if skill=="collision" else (-1050,-1260))
        boxes=scene.spatial.boxes
        spatial=scene.spatial if indexed else None
    trial = Trial(Course((x,y,height), 3500, -300, boxes),
                  tuple((str(k), (x+k,y,0)) for k in (1600,1700,1800,1900)))
    sim = Arena(trial, physics=physics,spatial=spatial)
    start = sim.reset()
    speed = {"slide": 300, "brake": 260, "air_turn": 240,
             "collision": 240}.get(skill, 240 if wall else 0)
    # Fixed test fixture only. Do not require a policy to discover the initial state.
    sim.state = replace(start, vel=(speed, 0, 0))
    states = [sim.state]
    for t in range(240):
        action = Action(forward=int(wall or skill in ("sprint", "collision")),
                        right=int(skill == "air_turn"),
                        jump=(skill in ("jump","double_jump") and t == 0
                              or skill == "double_jump" and t == 24
                              or skill == "wall_kick" and t == 6),
                        crouch=skill == "slide")
        s = sim.step(action)
        states.append(s)
        if (skill == "sprint" and s.tick == 60
                or skill == "brake" and s.speed == 0
                or skill in ("jump","double_jump","freefall","wall_kick") and s.grounded
                or skill == "air_turn" and s.tick == 24
                or skill == "slide" and not s.sliding
                or skill == "wall_run" and not s.wall
                or skill == "collision" and not s.vel[0]):
            return states
    raise ValueError("missing terminal event")


def _check(ok):
    if not ok:
        raise ValueError("incomplete or inconsistent synthetic trace")


def _gravity(states):
    # Recover gravity from velocities without reading physics parameters.
    _check(len(states) >= 3)
    rates = [(a.vel[2]-b.vel[2])/DT for a,b in zip(states,states[1:])]
    g = sum(rates)/len(rates)
    _check(g > 0 and max(abs(r-g) for r in rates) < 1e-6)
    for a,b in zip(states,states[1:]):
        _check(abs(b.pos[2]-a.pos[2]-(a.vel[2]+b.vel[2])*DT/2) < 1e-6)
    return g


def measure(skill, states):
    """60 Hz synthetic observations only. No inference of real capture metadata."""
    _check(skill in REQUIRED and 3 <= len(states) <= 241)
    for i,s in enumerate(states):
        _check(type(s.tick) is int and s.tick == i and not s.end
               and len(s.pos)==len(s.vel)==3
               and all(type(x) in (int,float) and isfinite(x) for x in (*s.pos,*s.vel)))
    a,b = states[0],states[-1]
    t = b.tick*DT
    path = sum(dist(x.pos[:2],y.pos[:2]) for x,y in zip(states,states[1:]))
    events = [(s.tick,e) for s in states for e in s.events]
    if skill == "sprint":
        _check(not events and b.tick == 60 and b.speed > 0 and b.grounded)
        onset = next(s.tick for s in states if s.speed == b.speed)
        values = (b.speed, onset*DT, path)
        labels = ["run"]
    elif skill == "brake":
        _check(not events and a.speed > 0 and not b.speed and states[-2].speed > 0)
        values = (t,path)
        labels = ["stop"]
    elif skill in ("jump","double_jump","freefall"):
        expected = [] if skill == "freefall" else [(1,"jump")]
        if skill == "double_jump":
            expected.append((25,"air_jump"))
        _check(events == expected+[(b.tick,"land")] and b.grounded
               and not any(s.grounded for s in states[1:-1]))
        i = expected[-1][0] if expected else 0
        g = _gravity(states[i:-1])
        # Solve the last interval up to the floor, before the contact velocity reset.
        last = states[-2]
        drop = last.pos[2]-b.pos[2]
        _check(drop > 0 and last.vel[2] < 0)
        impact = (last.vel[2]**2 + 2*g*drop)**.5
        remaining = 2*drop/(impact-last.vel[2])
        _check(0 < remaining <= DT+1e-9)
        duration = last.tick*DT+remaining
        if skill == "freefall":
            _check(not a.grounded and not a.vel[2])
            values = (g,duration,impact)
            labels = ["fall","ground"]
        else:
            _check(a.grounded and a.vel[2] == 0)
            if i > 1:
                _check(abs(_gravity(states[1:i])-g) < 1e-6)
            impulse = states[i].vel[2]+g*DT-states[i-1].vel[2]
            _check(abs(states[i].pos[2]-states[i-1].pos[2]
                       -(states[i].vel[2]+g*DT/2)*DT) < 1e-6)
            values = (impulse,max(s.pos[2] for s in states)-a.pos[2],duration)
            labels = ["jump"]+(["double"] if i>1 else [])+["ground"]
    elif skill == "air_turn":
        _check(not events and b.tick == 24 and not any(s.grounded for s in states))
        values = (degrees(atan2(b.vel[1],b.vel[0])),b.pos[1]-a.pos[1],b.speed)
        labels = ["turn"]
    elif skill == "slide":
        _check(events == [(1,"slide_start")] and not b.sliding
               and all(s.sliding for s in states[1:-1]))
        values = (a.speed,path,t)
        labels = ["slide","ground"]
    elif skill == "wall_run":
        _check(events == [(1,"wall_start"),(b.tick,"wall_end")]
               and all(s.wall for s in states[1:-1]) and not b.wall)
        last = states[-2]
        values = (last.pos[0]-a.pos[0],last.tick*DT,abs(last.pos[2]-a.pos[2]))
        labels = ["wall","air"]
    elif skill == "wall_kick":
        _check(events == [(1,"wall_start"),(7,"wall_jump"),(7,"wall_end"),(b.tick,"land")])
        g = _gravity(states[7:-1])
        values = (-states[7].vel[1],states[7].vel[2]+g*DT,
                  dist(b.pos[:2],states[6].pos[:2]))
        labels = ["wall","kick","ground"]
    else:
        _check(not events and b.pos[0]-a.pos[0] == 100 and not b.vel[0] and states[-2].vel[0]>0)
        # In this fixture the pre-impact velocity has reached a plateau.
        prev = states[-2]
        _check(prev.vel[0] == states[-3].vel[0])
        dt = (b.pos[0]-prev.pos[0])/prev.vel[0]
        _check(0 < dt <= DT+1e-9)
        values = (prev.tick*DT+dt,path,abs(b.vel[1]))
        labels = ["impact"]
    result = dict(zip(REQUIRED[skill],values,strict=True), events=labels)
    trial_score(skill,result,result)  # validate dictionary only
    return result


def suite(physics, *, scene=None, indexed=True):
    return {k: measure(k,maneuver(k,physics,scene=scene,indexed=indexed)) for k in REQUIRED}


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--breakwater",action="store_true")
    args=parser.parse_args()
    scene=None
    if args.breakwater:
        from tools.breakwater import Map
        scene=Map()
    print(json.dumps(dict(origin="synthetic", training_allowed=False,
                          profiles={k:suite(v,scene=scene) for k,v in PROFILES.items()}),
                     allow_nan=False))
