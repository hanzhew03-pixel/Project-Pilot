from pathlib import Path
import numpy as np,json,math
def decompose(q):
    b,u,d=q['events']
    if [b[-1],u[-1],d[-1]]!=['wall_start','key_release','wall_detach']:raise ValueError('order')
    leave=next(s for s in q['samples'] if s[9]=='leave' and s[0]<=b[0])
    h=q['t_host_hold_s']-q['t_engine_setup_s']
    expected=math.ceil(h*60)/60
    a,p=q['held']
    entry=expected-p[0]
    parts=[u[1]-h,-leave[1],entry-(b[1]-leave[1]),h-expected]
    if abs(sum(parts)-(a[0]-p[0]))>2e-6:raise ValueError('clock residual')
    return parts
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    data=json.loads((root/'release13.json').read_bytes())
    results=np.array([decompose(q) for q in data])*1000
    print(np.round(np.stack((results.min(0),results.mean(0),results.max(0))),3))
    print(np.round(results.sum(1),3))
