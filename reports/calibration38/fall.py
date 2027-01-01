"""Independent freefall check on existing frame pairs. No callback timestamps."""
from segment import here, Path, cfg, json, sys, l, math, outside
from collections import Counter
from statistics import median,mean


def clocks(a,b,dz,dt):
    if not (all(map(math.isfinite,(a,b,dz,dt))) and b<a<-1 and dz<0 and dt>0):
        raise ValueError('not a descending interval')
    speed=(a+b)/2
    seconds=dz/speed
    return [round(dt*60,5),round((a-b)/cfg['gravity']*144,5),
            round(seconds*144,5),round((a-b)/seconds,5)]


def run(root):
    out={}
    for sid in json.loads((here.parent/'calibration36/timing.json').read_bytes()):
        path=root/sid.split('_')[0]/(sid+'.log')
        tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='freefall']
        out[sid]=[clocks(a.vel[2],b.vel[2],b.pos[2]-a.pos[2],b.t-a.t)
                  for a,b in zip(tr['frames'],tr['frames'][1:])
                  if not a.grounded and not b.grounded and b.vel[2]<a.vel[2]<-1]
    return out


def report(rows):
    data=[r for group in rows.values() for r in group]
    print('groups',len(rows),'empty',[k for k,v in rows.items() if not v])
    print('pairs',len(data),'gravity',*[f(r[3] for r in data) for f in (min,median,max)])
    print('grid offset max',max(abs(t-round(t)) for t,*_ in data))
    print('same',sum(round(n)==round(m) for _,n,m,_ in data),
          'mean/max difference',*[f(abs(n-m) for _,n,m,_ in data) for f in (mean,max)])
    print('counts',Counter((round(t),round(n)) for t,n,m,g in data).most_common(8))
    print('outside',Counter(outside(round(t),round(n),round(m)) for t,n,m,g in data))
    print('by group',sum(any(outside(round(t),round(n),round(m)) for t,n,m,g in v)
                         for v in rows.values()))


if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:report(json.loads((here/'fall.json').read_bytes()))
