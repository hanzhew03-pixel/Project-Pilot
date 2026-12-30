"""Excluded-only brake alignment comparison. No changes to frozen scoring."""
from pathlib import Path
from dataclasses import replace
from bisect import bisect_left
import math
import sys

from replay16 import l
from evidence16 import events


def at_time(samples,t):
    """Linear observation of a completed monotone flat brake trace."""
    if not math.isfinite(t) or not samples or t<samples[0].t or t>samples[-1].t:
        raise ValueError("outside brake grid")
    times=[s.t for s in samples]
    if any(a>=b for a,b in zip(times,times[1:])):
        raise ValueError("clock not increasing")
    j=bisect_left(times,t)
    b=samples[j]
    if b.t==t:return b
    a=samples[j-1]
    if not (a.grounded and b.grounded) or a.impact or b.impact:
        raise ValueError("not flat coasting")
    u=(t-a.t)/(b.t-a.t)
    def blend(x,y):
        return tuple(i+(k-i)*u for i,k in zip(x,y))
    return replace(a,t=t,pos=blend(a.pos,b.pos),vel=blend(a.vel,b.vel),
                   ground_transition=None,events=())


def compare(e,trial):
    frames=trial['frames']
    if trial['t_end'] is None or trial['t_start'] is None or not frames:
        raise ValueError("missing source boundary")
    if [f.seq for f in frames]!=list(range(1,len(frames)+1)):
        raise ValueError("gap in source frames")
    real,old=l.slice_and_replay_maneuver(e,'brake',frames,trial['events'])
    n=math.ceil(real[-1].t*e.cfg['hz'])+4
    sched=l._build_causal_input_timeline(frames,trial['events'],t_start=0.,n_steps=n,hz=e.cfg['hz'])
    # No direction or button input is permitted in this passive segment.
    for q in sched:
        q.update(fwd=0.,right=0.,jump=False,crouch=False,stim=False)
    dense=l._run_60hz_causal_arena(e,start_pos=real[0].pos,start_vel=real[0].vel,
        start_yaw=frames[0].yaw,start_crouch=False,schedule=sched,lock_yaw_to_initial=True)
    new=[at_time(dense,s.t) for s in real]
    extract=l.gx.extract_brake
    ref=extract(real)
    def score(trace):
        return l.gx.pair_with_direction_check(ref,extract(trace))['score']
    interval=next((a.t,b.t) for a,b in zip(real,real[1:]) if math.hypot(*b.vel[:2])<=.001)
    grid=next(q.t for q in dense if math.hypot(*q.vel[:2])<=.001)
    return dict(old=score(old),new=score(new),left=interval[0],right=interval[1],
                grid=grid,inside=interval[0]<grid<=interval[1])


def audit(paths):
    e=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    cases=[]
    for num,path in enumerate(paths):
        records=["PP_M90 "+" ".join(p) for p in events(path)]
        for q in l.parse_m90_log(records).values():
            if q['skill']!='sprint_brake':continue
            try:
                row=compare(e,q)
            except (ValueError,StopIteration) as error:
                print("unverified",num,str(error))
                continue
            cases.append(row)
            print(len(cases),*(round(row[k],6) for k in ('old','new','left','right','grid')),row['inside'])
    print('total',len(cases),'old',sum(r['old']>=.9 for r in cases),
          'new',sum(r['new']>=.9 for r in cases),'inside',sum(r['inside'] for r in cases))


if __name__=='__main__':
    audit(sys.argv[1:])
