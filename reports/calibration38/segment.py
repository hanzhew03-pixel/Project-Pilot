"""Offline diagnostics only. Endpoint-derived counts never drive a scored replay."""
from pathlib import Path
import json,sys,math
from statistics import mean
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parents[1]/'tools/headless_arena'),str(here.parent/'calibration27')]
import live_gate_runner11 as l
import substep11 as sub
from phase27 import inferred
cfg=json.loads(Path(l.DEFAULT_CANDIDATE_CONFIG).read_bytes())
level=cfg['level_wall']

def stream(root):
    for sid,row in json.loads((here.parent/'calibration37/vertical.json').read_bytes()).items():
        path=root/sid.split('_')[0]/(sid+'.log')
        tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
        start=next(x for x in tr['frames'] if x.wall_running)
        frames={round((f.t-start.t)*60):f for f in tr['frames'] if f.wall_running and f.fwd>.5}
        prev=start
        for (i,_),(phase,*_) in zip(row['held'],row['segments'],strict=True):
            f=frames[i]
            dx=math.dist(prev.pos[:2],f.pos[:2])
            err,n,h=inferred(dx,math.hypot(*prev.vel[:2]),cfg['wall_speed'],cfg['wall_decay'])
            yield sid,phase,i,prev.vel[2],f.vel[2],f.pos[2]-prev.pos[2],n,err,h-math.hypot(*f.vel[:2]),round((f.t-prev.t)*60)
            prev=f

def boundary(vz,dt,base,sink,cut=None,rise=None):
    k=rise if cut is not None and rise is not None and vz>cut else base
    return (vz+sink)*math.exp(-k*dt)-sink

def step(v,dt,rule=None):
    rule=rule or sub.wall_vertical_exact_step
    return rule(v,dt,cfg['wall_vertical_decay'],level['sink'],level['rise_cutoff'],level['rise_decay'])


def local(v,dt,rule=None):
    if not math.isfinite(dt) or dt<=0:
        raise ValueError('bad duration')
    h=1/cfg['wall_substep']['rate']
    z=0.
    while dt>1e-12:
        use=min(h,dt)
        end=step(v,h,rule)
        z+=(v+(end-v)*.5*use/h)*use
        v=end
        dt-=use
    return v,z


def velocity_count(a,b):
    """First nearest native endpoint under the frozen level-wall law."""
    if not math.isfinite(a) or not math.isfinite(b) or not a>b>-level['sink']:
        raise ValueError('expected decaying speed')
    v=a
    for n in range(1,145):
        end=step(v,1/144)
        if end<=b:
            return n-1 if v-b<=b-end else n
        v=end
    raise ValueError('interval exceeds one second')


def outside(t,n,m):
    # For arbitrary starting phase, the count is floor or ceil(12*t/5).
    lo,hi=t*12//5,(t*12+4)//5
    return -1 if max(n,m)<lo else 1 if min(n,m)>hi else 0


def analyze(root):

    rows={}
    ref=json.loads((here.parent/'calibration37/vertical.json').read_bytes())
    for sid,phase,i,a,b,dz,n,err,dh,t in stream(root):
        group=rows.setdefault(sid,[])
        previous=ref[sid]['segments'][len(group)]
        if a>level['rise_cutoff']:
            phase='cut' if b<=level['rise_cutoff'] else 'fast'
        def diff(dt,rule=None):
            v,z=local(a,dt,rule)
            return [round(v-b,5),round(z-dz,5)]
        m=velocity_count(a,b)
        group.append(dict(phase=phase,t=t,n=n,m=m,dx=round(err,5),dv=round(dh,5),
                          continuous=previous[1:][::-1],restart=diff(t/60),
                          distance=diff(n/144),boundary=diff(n/144,boundary)))
    return rows


def summary(rows):
    for phase in ('fast','cut','rise','apex','sink'):
        samples=[r for group in rows.values() for r in group if r['phase']==phase]
        if not samples:continue
        print(phase,len(samples))
        for mode in ('continuous','restart','distance','boundary'):
            print(mode,*[round(mean(abs(r[mode][j]) for r in samples),5) for j in (0,1)])
        print('same, within one, both low, both high',
              sum(r['n']==r['m'] for r in samples),
              sum(abs(r['n']-r['m'])<=1 for r in samples),
              *[sum(outside(r['t'],r['n'],r['m'])==s for r in samples) for s in (-1,1)])


if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(analyze(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:summary(json.loads((here/'segments.json').read_bytes()))
