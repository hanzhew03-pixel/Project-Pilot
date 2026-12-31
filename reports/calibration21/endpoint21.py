"""Offline paired endpoint sensitivity. Only development batches 19/20."""
from pathlib import Path
from statistics import median
from unittest.mock import patch
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools/headless_arena'))
import live_gate_runner11 as l


def score(skill, a, b):
    fn = l.gx.EXTRACTORS[skill]
    p = l.gx.pair_with_direction_check(fn(a), fn(b))
    return p['score'] if p['direction_ok'] and p['event_match'] else 0.


def wall(arena, trial):
    frames, events = trial['frames'], trial['events']
    a,b = l.slice_and_replay_maneuver(arena,'wall_run',frames,events)
    start = next(f for f in frames if f.wall_running)
    up = min((e for e in events if e.kind=='axis' and e.t > start.t+.15 and e.fwd <= .1),
             key=lambda e:e.t)
    earlier = [f for f in frames if f.wall_running and f.t < up.t-1e-6 and f.fwd > .5]
    f = earlier[-1]
    same = [s for s in frames if abs(s.t-up.t)<=1e-6]
    if abs(a[-1].t-(up.t-start.t))>1e-5:
        raise ValueError('non-release endpoint')
    if a[-1].vel!=up.vel or a[-1].pos!=up.pos:
        raise ValueError('unexpected merged state')
    t = f.t-start.t
    ix = min(range(len(b)),key=lambda i:abs(t-b[i].t))
    if abs(b[ix].t-t)>.00005:
        raise ValueError('no matched tick')
    old = [s for s in a if s.t <= t+1e-6]
    if old[-1].vel!=f.vel or old[-1].pos!=f.pos:
        raise ValueError('ambiguous held endpoint')
    return dict(release=score('wall_run',a,b), held=score('wall_run',old,b[:ix+1]),
                vz_release=b[-1].vel[2]-up.vel[2],vz_held=b[ix].vel[2]-f.vel[2],
                dz_release=b[-1].pos[2]-up.pos[2],dz_held=b[ix].pos[2]-f.pos[2],
                interval=up.t-f.t, same_delta=up.vel[2]-same[0].vel[2] if same else None)


def crossing(trace):
    """Diagnostic for a vertical drop onto flat ground. Reject outside-bracket roots."""
    i = next((j for j,p in enumerate(trace) if p.grounded), None)
    if i is None or i < 2:
        return None
    prev, air, floor = trace[i-2:i+1]
    if not prev.t < air.t < floor.t or any(p.wall_normal is not None for p in (prev,air,floor)):
        return None
    if math.dist(air.pos[:2],floor.pos[:2]) > .01:
        return None
    g = (prev.vel[2]-air.vel[2])/(air.t-prev.t)
    height = air.pos[2]-floor.pos[2]
    speed = -air.vel[2]
    if not all(math.isfinite(q) and q>0 for q in (g,height,speed)):
        return None
    dt = 2*height/(speed+math.sqrt(speed**2+2*g*height))
    return air.t+dt if dt <= floor.t-air.t else None


def fall(arena, trial):
    hits = []
    original=l._run_60hz_causal_arena
    def observed(*args,**kwargs):
        kwargs['floor_touches']=hits
        return original(*args,**kwargs)
    with patch.object(l,'_run_60hz_causal_arena',observed):
        a,b=l.slice_and_replay_maneuver(arena,'freefall',trial['frames'],trial['events'])
    h = next(s for s in hits if s.t <= a[-1].t)
    first = next(i for i,s in enumerate(a) if s.grounded)
    sim_first = next(i for i,s in enumerate(b) if s.grounded)
    cut = [s for s in b if s.t<h.t-1e-6 and not s.grounded]+[h]
    if any(s.grounded and s.t < h.t-1e-6 for s in b):
        raise ValueError('ground before sweep')
    return dict(grid=score('freefall',a,b), sweep=score('freefall',a,cut),
                real_cross=crossing(a),sim_cross=crossing(b),
                real_lo=a[first-1].t,real_hi=a[first].t,sim_grid=b[sim_first].t,sim_hit=h.t,
                initial_vz=a[0].vel[2], initial_z_delta=b[0].pos[2]-a[0].pos[2],
                initial_vz_delta=b[0].vel[2]-a[0].vel[2])


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    results={}
    for n,count in ((19,6),(20,4)):
        for i in range(1,count+1):
            prefix=f'dev{n}b{i}'
            for j in (1,2,3):
                sid=f'{prefix}_s{j:02d}'
                trials=l.parse_m90_log((root/prefix/(sid+'.log')).read_text(encoding='utf8').splitlines())
                def get(skill):
                    v, = [v for (r,t),v in trials.items() if r==prefix+'_m'
                          and t.startswith(sid+'_t') and v['skill']==skill]
                    return v
                results[sid] = dict(**wall(arena,get('wall_run')),**fall(arena,get('freefall')))
    return results


def report(d):
    for key in ('release','held','grid','sweep'):
        print(key,sum(v[key]>=.9 for v in d.values()), [(k,round(v[key],4)) for k,v in d.items() if v[key]<.9])
    for key in ('vz_release','vz_held','dz_release','dz_held','initial_z_delta','initial_vz_delta','same_delta'):
        vals=[v[key] for v in d.values() if v[key] is not None]
        print(key,len(vals),sum(x>0 for x in vals),round(median(vals),4),round(min(vals),4),round(max(vals),4))
    print('median paired vz change',median(v['vz_release']-v['vz_held'] for v in d.values()))


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        report(json.loads(Path(__file__).with_name('paired.json').read_bytes()))
