"""Cohort comparison for sustained and early wall states."""
from clock27 import l,math,json,sys,mean,Path
from release27 import here
from collections import defaultdict


def analyze(root):
    rows={}
    split=json.loads((here/'split.json').read_text())
    for name,group in split.items():
        buckets=defaultdict(list)
        for sid,(base,_) in group.items():
            if not sid.startswith(('dev19b','dev20b','dev21b','dev22b','dev23b','dev27b')):
                raise ValueError('development only')
            path=root/sid.split('_')[0]/(sid+'.log')
            tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
            frames=[x for x in tr['frames'] if x.wall_running]
            f=frames[0]
            release=next(e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f.t+.15)
            dz=release.pos[2]-f.pos[2]
            start=next(e for e in tr['events'] if e.kind=='wall_start')
            d=math.dist(start.pos[:2],f.pos[:2])
            v0=math.hypot(*f.vel[:2])
            r=rows[sid]=dict(v=v0,vz=f.vel[2],first_d=d,dz=dz,duration=release.t-f.t,
                             signed_error=base[3]*(1 if dz>0 else -1),score=base[0])
            buckets[f.vel[2]>=220].append(r)
        for key,values in buckets.items():
            print(name,key,len(values),sum(r['score']<.9 for r in values),round(mean(r['signed_error'] for r in values),4),
                  round(mean(abs(r['signed_error']) for r in values),4),file=sys.stderr)
    return rows


if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1])),indent=1))
