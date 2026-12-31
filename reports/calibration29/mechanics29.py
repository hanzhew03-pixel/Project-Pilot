"""Counterfactual input probes on a synthetic straight wall. Not live evidence."""
from pathlib import Path
import json
import sys
import math
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from training import PilotArenaEnv


def probe(boost, start, ticks, duck_frame, jump_frame):
    env = PilotArenaEnv("wall_corridor", allow_tactical=True, enable_sensors=False)
    env.reset()
    a = env.arena
    a.reset((240., 56., 40.))
    a.vel[:] = (start, 0., 90.)
    rows = []
    for i in range(ticks):
        a.step((1., 0.), sprint=True, crouch=i>=duck_frame, jump=i==jump_frame,
               wall_side=(0., 1., 0.), view_yaw=0., view_pitch=0.,
               tactical=boost and i==0)
        if a.overlap(a.feet, a.half(a.hull_low)):
            raise ValueError("unexpected collision")
        rows.append(dict(events=list(a.events), vxy=round(math.hypot(*a.vel[:2]),5),
                         vz=round(float(a.vel[2]),5), z=round(float(a.feet[2]),5),
                         attached=a.wall_normal is not None, double=bool(a.double_available),
                         low=bool(a.hull_low)))
    return rows


def run():
    cases = {}
    for boost in (False, True):
        for speed in (260., 380., 468.):
            for delay in (0,1,6,18):
                n=delay+1
                pair = [probe(boost,speed,n,duck,delay)[-1] for duck in (99,delay)]
                cases[f"stim{int(boost)}_{int(speed)}_kick{delay}"]=pair
            pair = [probe(boost,speed,6,duck,99)[-1] for duck in (99,0)]
            cases[f"stim{int(boost)}_{int(speed)}_contact"]=pair
    return cases


if __name__=="__main__":
    print(json.dumps(run(),indent=1,allow_nan=False))
