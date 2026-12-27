"""Estimate local components of wall departures; surface normal is not recorded."""
import argparse
from dataclasses import replace
import json
from math import hypot,sin,cos,radians

from tools.jump_phase import envelope
from tools.mixed_audit import prefix,records,contact
from tools.momentum_lab import fixture,wall
from tools.pilot_sim import Action,HZ
from tools.urban_arena import _contact
from tools.roof_drill import CANDIDATE
from tools.wall_chain import scenes


def resolve(a,b,rotation=0.):
    """Use the preceding horizontal velocity as a tangent proxy.
    The normal travel time assumes zero earlier normal displacement and
    uninterrupted constant outward speed after the kick.
    """
    if contact(a)!="wall" or contact(b)!="air" or b["jump_pressed"] is not True:
        raise ValueError("expected a wall release with a jump flag")
    x,y=a["velocity"][:2]
    u,v,w=b["velocity"]
    mag=hypot(x,y)
    if mag<1:
        raise ValueError("unidentifiable tangent")
    c,s=cos(radians(rotation)),sin(radians(rotation))
    tx,ty=(x*c-y*s)/mag,(x*s+y*c)/mag
    dx,dy=[n-m for n,m in zip(b["position"][:2],a["position"][:2])]
    normal=tx*v-ty*u
    if abs(normal)<1:
        raise ValueError("unidentifiable normal")
    dt=b["time_s"]-a["time_s"]
    elapsed=(tx*dy-ty*dx)/normal
    if not 0<=elapsed<=dt<=.15:
        raise ValueError("time outside contact interval")
    tangent=tx*u+ty*v
    return dict(normal=abs(normal),prior=mag,tangent=tangent,elapsed=elapsed,
                vertical=w+600*elapsed,
                tangent_residual=abs(tx*dx+ty*dy-tangent*elapsed-mag*(dt-elapsed)))


def held_probe(physics,speed):
    """Seed a previously attached wall state. No claim that entry occurred here."""
    env=fixture(scenes()["city"],(1250,201,100),(speed,0,0),physics)
    face=_contact(env.state.pos,env.hulls[0])
    if not face or face[:2]!=(1,1):
        raise ValueError("missing reference wall")
    env.state=replace(env.state,wall=face,used_wall=face,wall_ticks=1)
    state=env.step(Action(forward=1,jump=True))
    return state.vel if "wall_jump" in state.events else None


def evaluate(data):
    edges=[(a,b) for a,b in zip(data,data[1:]) if contact(a)=="wall" and contact(b)=="air"
           and b["jump_pressed"] is True]
    if not edges:
        raise ValueError("no comparable wall releases")
    rows=[resolve(*e) for e in edges]
    rotated=[resolve(*e,angle) for e in edges for angle in (-2,2)]
    stats={}
    for key in ("normal","vertical","elapsed","tangent_residual"):
        stats[key]=envelope([r[key] for r in rows])
        stats[key+"_tilted"]=envelope([r[key] for r in rotated])
    models={}
    for name,phys in (("baseline",CANDIDATE),
                      ("kick",replace(CANDIDATE,kick_normal=205,kick_vertical=230)),
                      ("raised",replace(CANDIDATE,kick_normal=205,kick_vertical=230,horizontal_cap=500)),
                      ("held",replace(CANDIDATE,kick_normal=205,kick_vertical=230,
                                      horizontal_cap=500,held_kick_min=150))):
        # The trace was already on the wall. Also check the fresh-entry rule separately.
        errors=[]
        fresh=0
        for r in rows:
            fresh+=int(wall(scenes()["city"],velocity=r["prior"],side=1,sign=1,
                            detach=1,physics=phys)["kick_velocity"] is not None)
            v=held_probe(phys,r["prior"])
            if v:
                errors.append((abs(v[0]-r["tangent"]),abs(v[1]-r["normal"]),
                               abs(v[2]+phys.gravity/HZ-r["vertical"])))
        models[name]=dict(probe_kicks=len(errors),fresh=fresh,no_kick=len(rows)-len(errors),
                          above_cap=sum(hypot(r["normal"],r["tangent"])>phys.horizontal_cap for r in rows),
                          max_tangent_error=max((e[0] for e in errors),default=None),
                          max_normal_error=max((e[1] for e in errors),default=None),
                          max_vertical_error=max((e[2] for e in errors),default=None))
    return dict(origin="030_training_prefix",independent=False,training_allowed=False,
                edges=len(rows),proxy=stats,one_step=models)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    print(json.dumps(evaluate(records(prefix(parser.parse_args().archive))),allow_nan=False))
