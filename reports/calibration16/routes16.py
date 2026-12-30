"""Offline-only synthetic sensitivity study. Does not score held-out data."""
from pathlib import Path
from collections import Counter
import math
import json
import sys

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'tools/headless_arena'
sys.path.insert(0,str(SRC))
import live_gate_runner11 as runner


def run(e,plan,trigger,lag,delay=1):
    hz=e.cfg['hz']
    k=math.ceil((plan['wall_pre_kick_s']+.06)*hz)+lag
    e.reset(plan['origin'])
    e.vel[:]=plan['launch_vel']
    yaw=plan['yaw']
    view=yaw
    peak=0.
    exit_speed=land=next_speed=rebounce=None
    launch_tick={'off':None,'before':0,'after':k+1}[trigger]
    for j in range(k+95):
        old=view
        if e.wall_normal is not None:
            view=e.passive_wall_yaw(yaw)
        fwd=j<k+4
        e.step((int(fwd),0),sprint=fwd,crouch=j>=k+12,
               jump=j==k or j==rebounce,wall_side=(1,0,0),
               tactical=j==launch_tick,view_pitch=0.,view_yaw=view,view_yaw_start=old)
        speed=math.hypot(*e.vel[:2])
        peak=max(speed,peak)
        if 'kick' in e.events:exit_speed=speed
        if j>k+4 and land is None and runner.gx._arena_grounded(e) and e.wall_normal is None:
            land=list(map(float,e.feet))
            rebounce=j+delay
        if j==rebounce and 'jump' not in e.events:break
        if rebounce is not None and j==rebounce+1:
            if e.vel[2]>0 and not runner.gx._arena_grounded(e):next_speed=speed
            break
    return dict(peak=peak,exit=exit_speed,land=land,next_speed=next_speed,
                complete=exit_speed is not None and next_speed is not None,
                over=peak>runner.sg.ROUTE_SAFETY_CAP_HU_S)


def main():
    e=runner.Arena(runner.Geometry(runner.DEFAULT_ANGEL_CITY_ROOT),runner.DEFAULT_CANDIDATE_CONFIG)
    plans=json.loads((SRC/'stim_motion_v1_manifest.json').read_bytes())['sessions']
    print('Order',Counter((p['wall_sign'],p['pair_order'][0]) for p in plans))
    for trigger in ('off','before','after'):
        rows=[run(e,p,trigger,t) for p in plans for t in (-1,0,1)]
        print(trigger,len(rows),'complete',sum(r['complete'] for r in rows),
              'over',sum(r['over'] for r in rows),'peak range',
              *(round(fn(r['peak'] for r in rows),3) for fn in (min,max)),
              'landing z',sorted({round(r['land'][2],1) for r in rows if r['land']}))


if __name__=='__main__':
    main()
