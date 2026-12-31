"""Distance-domain diagnostic only. Never feeds observations into the simulator."""
import math
from statistics import mean


def inferred(dx,v,target,k,hz=144):
    if not all(math.isfinite(x) and x>0 for x in (v,target,k,hz)) or not 0<=dx<math.inf:
        raise ValueError('invalid segment')
    best=(abs(dx),0,v)
    x=0.
    for i in range(1,int(hz)+1):
        v=target+(v-target)*math.exp(-k/hz)
        x+=v/hz
        if abs(x-dx)<best[0]:
            best=abs(x-dx),i,v
        if x>=dx:
            return best
    raise ValueError('segment too long')


def phase(frames,release,cfg):
    pts=[f for f in frames if f.wall_running and f.t<release.t-1e-5]
    result=[]
    for a,b in zip(pts,pts[1:]+[release]):
        dx=math.dist(a.pos[:2],b.pos[:2])
        err,n,v=inferred(dx,math.hypot(*a.vel[:2]),cfg['wall_speed'],cfg['wall_decay'])
        result.append(dict(segment='release' if b is release else 'first' if a is pts[0] else 'held',
                           ms=1000*(b.t-a.t-n/144),dx_abs=err,dv=v-math.hypot(*b.vel[:2]),steps=n))
    return result
