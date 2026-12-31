"""Read-only development A/B. No frozen-plan input and no configuration writes."""
from pathlib import Path
from dataclasses import replace
from itertools import combinations
from statistics import median
from unittest.mock import patch
import sys
import math
import json

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration22'))
from precheck22 import l,checked_trials
import observation22 as o


def ground(trace,skill):
    sprint=skill=='sprint'
    speeds=[math.hypot(*s.vel[:2]) for s in trace]
    if not speeds or any(not b.t>a.t for a,b in zip(trace,trace[1:])):
        return None,"boundary"
    peak=max(speeds)
    i=next((i for i,v in enumerate(speeds) if v==peak),None) if sprint else next(
        (i for i,v in enumerate(speeds) if v<=.001),None)
    if not i or not all(math.isfinite(v) for v in speeds):
        return None,'boundary'
    a,b=trace[i-1:i+1]
    if not all(l.gx._is_floor_grounded(s) for s in (a,b)):
        return None,'contact'
    if any(s.ground_transition for s in trace):
        return None,'explicit'
    v=speeds[i-1]
    dt=b.t-a.t
    d=math.dist(a.pos[:2],b.pos[:2])
    if not all(math.isfinite(z) and z>0 for z in (dt,d)):
        return None,'no_displacement'
    ref=b if sprint else a
    dot=sum((b.pos[k]-a.pos[k])*ref.vel[k] for k in range(2))
    if not math.isclose(dot,d*speeds[i if sprint else i-1],rel_tol=1e-6):
        return None,'direction'
    if sprint:
        if any(w>=.99*peak for w in speeds[:i]) or i+1>=len(trace) or not math.isclose(speeds[i+1],peak,abs_tol=.001):
            return None,'no_plateau_or_earlier_threshold'
        reach=2*(peak*dt-d)/(peak-v)
        frac=(.99*peak-v)/(peak-v)
    else:
        if speeds[i]!=0 or v<=.001:
            return None,'no_zero'
        reach=2*d/v
        frac=1-.001/v
    if not 0<reach<=dt:
        return None,'outside'
    return a.t-trace[0].t+reach*frac,'ok'


def falling(trace,robust):
    i=next((i for i,x in enumerate(trace) if l.gx._is_floor_grounded(x)),None)
    if i is None or i<2 or any(l.gx._is_wall_contact(s) for s in trace[:i+1]):
        return None,'contact',None
    air,floor=trace[i-1:i+1]
    if any(not math.dist(s.pos[:2],floor.pos[:2])<=.01 for s in trace[:i]):
        return None,'drift',None
    points=trace[:i] if robust else trace[i-2:i]
    if robust and len(points)<4:
        return None,'short',None
    if any(not b.t>a.t for a,b in zip(trace,trace[1:])):
        return None,"invalid",None
    slopes=[(a.vel[2]-b.vel[2])/(b.t-a.t) for a,b in combinations(points,2)]
    g=median(slopes)
    h=air.pos[2]-floor.pos[2]
    v=-air.vel[2]
    if not all(math.isfinite(q) and q>0 for q in [h,v,*slopes]):
        return None,'invalid',None
    t=air.t+2*h/(math.sqrt(v*v+2*g*h)+v)
    err=1000*(t-floor.t)
    if not air.t<t<=floor.t:
        return None,'outside',err
    return l.gx.extract_freefall([*trace[:i],replace(floor,t=t),*trace[i+1:]]),'ok',err


def metric(x,y):
    s,event=l.motion_gate._exact_score(x.skill,x.record,y.record)
    return float(s) if event and x.direction==y.direction else 0.


def wall(arena,tr,axes,yaw):
    f=next(x for x in tr['frames'] if x.wall_running)
    original=l._run_60hz_causal_arena
    info={}
    def wrapped(*args,**kw):
        sch=kw['schedule']
        causal=l._build_causal_input_timeline(tr['frames'],tr['events'],t_start=f.t,
                                             n_steps=len(sch),hz=arena.cfg['hz'])
        info['input_different']=sum((x['fwd'],x['right'])!=(1.,0.) for x in causal)
        if axes:
            for x,y in zip(sch,causal):
                x.update(fwd=y['fwd'],right=y['right'])
        if yaw=='recorded':
            for x,y in zip(sch,causal):
                x.update(yaw=y['yaw'],yaw_start=y['yaw_start'])
        kw['use_passive_wall_yaw']=yaw=='passive'
        return original(*args,**kw)
    with patch.object(l,'_run_60hz_causal_arena',wrapped):
        a,b=l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'])
    x,y=map(l.gx.extract_wall_run,(a,b))
    def rate(x):
        return x.record['distance']/x.record['duration']
    return dict(**info,score=metric(x,y),speed_error=rate(y)-rate(x),
                dz_error=y.record['height_change']-x.record['height_change'],
                distance_error=y.record['distance']/x.record['distance']-1)


def analyze(arena,tr,skill):
    if skill=='wall_run':
        return {tag:wall(arena,tr,axes,yaw) for tag,axes,yaw in (
            ('base',False,'passive'),('axis',True,'passive'),
            ('fixed',False,'fixed'),('observed_yaw',True,'recorded'))}
    a,b=l.slice_and_replay_maneuver(arena,skill,tr['frames'],tr['events'])
    x,y,method=o.paired(skill,a,b)
    info=dict(base=metric(x,y),method=method)
    if skill=='freefall':
        sides=[]
        for trace in (a,b):
            check,reason,ms=falling(trace,False)
            alt,code,alt_ms=falling(trace,True)
            sides.append((alt,[reason,ms,code,alt_ms]))
        u,v=[s[0] for s in sides]
        info['bounds']=[s[1] for s in sides]
        if u is None or v is None:
            u,v=map(l.gx.extract_freefall,(a,b))
        info['alt']=metric(u,v)
    else:
        (u,r),(v,s)=ground(a,skill),ground(b,skill)
        info['reason']=[r,s]
        info['alt']=info['base']
        if u is not None and v is not None:
            field='accel_time' if skill=='sprint' else 'stop_time'
            info['alt']=metric(replace(x,record={**x.record,field:u}),replace(y,record={**y.record,field:v}))
    return info


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for n,count in ((19,6),(20,4),(21,3),(22,4),(23,4)):
        for i in range(1,count+1):
            prefix=f'dev{n}b{i}'
            for j in l.build_frozen_motion_90_plan('dryrun',seed=n*1000+i,prefix=prefix)['plans'][:12 if n==21 else 3]:
                sid=j['session']
                path=root/prefix/(sid+'.log')
                if n==21:
                    trials={v['skill']:v for v in l.parse_m90_log(path.read_text().splitlines()).values()}
                    if set(trials)!={'wall_run','freefall'}:
                        raise ValueError('missing stress trial')
                else:
                    trials=checked_trials(path,j,prefix)
                row=out[sid]={}
                for skill in ('wall_run','freefall') if n==21 else ('sprint','brake','freefall','wall_run'):
                    v=trials['sprint_brake' if skill in ('sprint','brake') else skill]
                    if skill=='freefall' and not any(f.vel[2]<-1 for f in v['frames']):
                        row[skill]=dict(unverified=True)
                        continue
                    row[skill]=analyze(arena,v,skill)
    return out


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),allow_nan=False,indent=1))
