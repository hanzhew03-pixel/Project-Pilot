"""Fit a candidate on dev19/20 interior frames only. Evaluate using the full simulator."""
from pathlib import Path
import sys
import numpy as np
from compare22 import l


def observations(root):
    groups=[]
    for n in (19,20):
        for path in sorted(root.glob(f'dev{n}b?/*.log')):
            tr,=[v for v in l.parse_m90_log(path.read_text().splitlines()).values() if v['skill']=='wall_run']
            frames=[f for f in tr['frames'] if f.wall_running]
            f0=frames[0]
            release=min(e.t for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f0.t+.15)
            obs=[(f.t-f0.t,f.pos[2]-f0.pos[2],f.vel[2]) for f in frames[1:] if f.t<release-1e-6 and f.fwd>.5]
            if len(obs)<2:
                raise ValueError("missing motion")
            groups.append((f0.vel[2],obs))
    if len(groups)!=30:
        raise ValueError("incomplete fit set")
    return groups


def predict(groups,rise,sink,cutoff=120):
    v0,dt,dz,vz,wt=np.array([(s,t,z,v,1/len(obs)) for s,obs in groups for t,z,v in obs]).T
    r=np.arange(0,int(dt.max()*144)+2)/144.
    t=np.minimum(r[None,:],dt[:,None])
    cross=np.maximum(0,np.log((v0+sink)/(cutoff+sink))/rise)
    terminal=np.where(v0>cutoff,cutoff,v0)+sink
    velocity=np.where(r[None,:]<cross[:,None],(v0[:,None]+sink)*np.exp(-rise*r[None,:]),
                      terminal[:,None]*np.exp(-4*(r[None,:]-cross[:,None])))-sink
    duration=np.diff(t)
    area=np.sum(duration*(velocity[:,:-1]+72*duration*np.diff(velocity)),axis=1)
    end=velocity[np.arange(len(dt)),np.ceil(dt*144-.002).astype(int)]
    return np.average(np.abs(area-dz),weights=wt),np.average(np.abs(end-vz),weights=wt)


if __name__=='__main__':
    groups=observations(Path(sys.argv[1]))
    grid=[(*predict(groups,r/10,s/2),r/10,s/2) for r in range(47,60) for s in range(108,129)]
    base=predict(groups,5.3,58.)
    print('ordinary height MAE, vz MAE, rise, sink')
    print('base',base)
    print('height',min(grid))
    print('velocity',min(grid,key=lambda x:x[1]))
    print('normalized joint',min(grid,key=lambda x:x[0]/base[0]+x[1]/base[1]))
