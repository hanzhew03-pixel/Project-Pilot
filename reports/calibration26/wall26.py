"""Interior wall velocity vs scored distance rate. Local development logs only."""
import json
import math
import sys
from statistics import median
from pathlib import Path
from unittest.mock import patch
from diagnose26 import l,wall


def inspect(arena,tr):
    f=next(x for x in tr['frames'] if x.wall_running)
    release=next(e for e in tr['events'] if e.kind=='axis' and e.t>f.t+.15 and e.fwd<=.1)
    a,b=l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'])
    hz=arena.cfg['hz']
    sch=l._build_causal_input_timeline(tr['frames'],tr['events'],t_start=f.t,n_steps=len(b)-1,hz=hz)
    changed=[i for i,r in enumerate(sch) if (r['fwd'],r['right'])!=(1,0)]
    if changed!=[len(sch)-1] or sch[-1]['fwd']>.1:
        raise ValueError('unexpected input pattern')
    def speed(x):
        return math.hypot(*x.vel[:2])
    def dist(x,y):
        return math.dist(x.pos[:2],y.pos[:2])
    points=[]
    profile=[]
    for x in a[1:]:
        t=x.t-a[0].t
        if t>=release.t-f.t-.5/hz or t<.05:
            continue
        y=min(b,key=lambda q:abs(q.t-b[0].t-t))
        if abs(y.t-b[0].t-t)<.0001:
            profile.append([round(t,5),speed(y)-speed(x)])
            points.append((speed(y)-speed(x),(dist(y,b[0])-dist(x,a[0]))/t))
    if not points:
        raise ValueError('no aligned interior samples')
    last=next(x for x in reversed(tr['frames']) if f.t<x.t<release.t-.001 and x.wall_running)
    span=release.t-last.t
    def end_error(x,y):
        end=min(b,key=lambda v:abs(v.t-b[0].t-(y.t-f.t)))
        return dist(b[0],end)-dist(x,y)
    return dict(last_frame_error=end_error(f,last),release_error=end_error(f,release),
                axis_lag_ms=1000*(span-2*dist(last,release)/(speed(last)+speed(release))),
                frame_gap_ms=1000*span,profile=profile,samples=len(points),v=median(p[0] for p in points),dx_rate=median(p[1] for p in points),
                release_after_step_start_ms=1000*(release.t-f.t-(len(sch)-1)/hz),
                dt_ms=1000*((b[-1].t-b[0].t)-(a[-1].t-a[0].t)))


def coast_once(arena,tr,score):
    """Counterfactual only. Coast for one 60 Hz interval at slice start."""
    import substep11
    original=substep11._wall_tangential_step
    left=1/arena.cfg['hz']
    def coast(v,target,dt,cfg):
        nonlocal left
        wait=min(left,dt)
        left-=wait
        return original(v,target,dt-wait,cfg)
    with patch.object(substep11,'_wall_tangential_step',coast):
        result=wall(arena,tr,False,'passive') if score else inspect(arena,tr)['profile']
    if left>1e-8:
        raise ValueError('no wall interval')
    return result


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    trials={}
    for sid in sorted(json.loads(Path(__file__).with_name('results.json').read_text())):
        path=root/sid.split('_')[0]/(sid+'.log')
        tr,=[v for v in l.parse_m90_log(path.read_text().splitlines()).values() if v['skill']=='wall_run']
        trials[sid]=tr
        out[sid]=inspect(arena,tr)
    fit=[s for s in trials if s.startswith(('dev19','dev20'))]
    if len(fit)!=30:
        raise ValueError('wrong fit subset')
    base=arena.cfg['wall_speed']
    def predict(sid,target):
        with patch.dict(arena.cfg,wall_speed=target):
            return wall(arena,trials[sid],False,'passive')
    roots=[]
    for sid in fit:
        err=predict(sid,base)['speed_error']
        slope=(err-predict(sid,base-10)['speed_error'])/10
        if slope<=0:
            raise ValueError('nonpositive sensitivity')
        roots.append(base-err/slope)
    target=median(roots)
    decay=arena.cfg['wall_decay']
    num=den=0.
    for sid in fit:
        with patch.dict(arena.cfg,wall_decay=decay-.25):
            probe=inspect(arena,trials[sid])['profile']
        base_profile=out[sid]['profile']
        for (t,err),(u,shift) in zip(base_profile,probe,strict=True):
            if t!=u:
                raise ValueError('time grid changed')
            derivative=(err-shift)/.25
            num+=err*derivative/len(probe)
            den+=derivative**2/len(probe)
    fitted_decay=decay-num/den
    for sid,r in out.items():
        with patch.dict(arena.cfg,wall_decay=fitted_decay):
            r['decay_candidate']=wall(arena,trials[sid],False,'passive')
            r['decay_profile']=inspect(arena,trials[sid])['profile']
        r['coast_candidate']=coast_once(arena,trials[sid],True)
        r['coast_profile']=coast_once(arena,trials[sid],False)
        r['candidate']=predict(sid,target)
        with patch.dict(arena.cfg,wall_speed=target):
            r['shifted_profile']=inspect(arena,trials[sid])['profile']
    if arena.cfg['wall_speed']!=base:
        raise ValueError('restore')
    return dict(base=base,target=target,decay=decay,fitted_decay=fitted_decay,rows=out)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),allow_nan=False,indent=1))
