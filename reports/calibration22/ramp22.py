"""Offline sensitivity of one additional vertical decay coefficient. No config writes."""
import numpy as np
from wall_fit22 import observations
from pathlib import Path
import sys


def fit(groups):
    v0,dt,dz,vz,wt=np.array([(s,t,z,v,1/len(obs)) for s,obs in groups for t,z,v in obs]).T
    m=np.arange(0,0.0201,.0005)[:,None]
    current=np.broadcast_to(v0,(len(m),len(v0)))
    z=np.zeros_like(current)
    for j in range(int(max(dt)*144)+1):
        remaining=np.maximum(0.,np.minimum(1/144,dt-j/144))
        rate=5.3+m*np.maximum(0.,current-120.)
        cross=np.clip(np.log((current+58.)/178.)/rate,0.,1/144)
        end=(current+58.)*np.exp(-rate*cross-4.*(1/144-cross))-58.
        z=z+remaining*(current+72*remaining*(end-current))
        current=np.where(remaining>1.e-5,end,current)
    ez=np.average(abs(z-dz),axis=1,weights=wt)
    ev=np.average(abs(current-vz),axis=1,weights=wt)
    i=np.argmin(ez/ez[0]+ev/ev[0])
    print('base',ez[0],ev[0],'opt',m[i,0],ez[i],ev[i])
    return m[i,0]


if __name__=='__main__':
    fit(observations(Path(sys.argv[1])))
