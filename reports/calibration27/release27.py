"""Check endpoint state using displacement as an independent diagnostic, never a gate."""
import json,sys,math
from statistics import mean
from pathlib import Path
from clock27 import l
from phase27 import inferred

here=Path(__file__).resolve().parent


def residual(a,b,cfg,idle):
    dx=math.dist(a.pos[:2],b.pos[:2])
    v=math.hypot(*a.vel[:2])
    target=cfg['wall_speed']
    k=cfg['wall_decay']
    _,n,_=inferred(dx,v,target,k)
    if n<idle:
        return None
    x=0.
    for i in range(n):
        v=target+(v-target)*math.exp(-k/144) if i<n-idle else v*math.exp(-cfg['wall_idle_decay']/144)
        x+=v/144
    return [v-math.hypot(*b.vel[:2]),x-dx]


def measure(tr,cfg):
    f=next(x for x in tr['frames'] if x.wall_running)
    release=next(e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f.t+.15)
    pts=[x for x in tr['frames'] if f.t<=x.t<release.t-1e-5 and x.wall_running]
    return {name:[residual(a,b,cfg,i) for i in range(3)]
            for name,a,b in [('held',pts[-2],pts[-1]),('release',pts[-1],release)]}


def run(root):
    cfg=json.loads(Path(l.DEFAULT_CANDIDATE_CONFIG).read_text())
    out={}
    for group,src in [('old',here.parent/'calibration26'),('new',here)]:
        ids=json.loads((src/'results.json').read_text())
        rows=out[group]={}
        for sid in ids:
            if not sid.startswith(('dev19b','dev20b','dev21b','dev22b','dev23b','dev27b')):
                raise ValueError('development only')
            path=root/sid.split('_')[0]/(sid+'.log')
            tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
            rows[sid]=measure(tr,cfg)
        for name in ('held','release'):
            for i in range(3):
                r=[v[name][i] for v in rows.values() if v[name][i] is not None]
                print(group,name,i,len(r),*[round(mean(abs(x[j]) for x in r),4) for j in range(2)],file=sys.stderr)
    return out


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
