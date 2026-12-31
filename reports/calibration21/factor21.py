"""Stratified development protocol. Preserve incomplete observations explicitly."""
from pathlib import Path
from statistics import median
import json
import math
import sys
from endpoint21 import wall, fall, l, score
from plan21 import build


def collect(root, batches):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for i in range(1,batches+1):
        prefix=f'dev21b{i}'
        for job in build(l,prefix):
            sid=job['session']
            p=job['trials']['wall_run']
            path=root/prefix/(sid+'.log')
            trials=l.parse_m90_log(path.read_text(encoding='utf8').splitlines())
            if len(trials)!=2:
                raise ValueError('trial count')
            row=out[sid]=dict(sign=p['wall_sign'],hold=p['wall_hold_s'],
                              scale=round(math.hypot(*p['launch_vel'][:2])/260,2))
            for k,skill in enumerate(job['order']):
                v=trials[prefix+'_m',sid+'_t'+str(k)]
                if v['skill']!=skill or v['t_start'] is None or v['t_end'] is None:
                    raise ValueError('job mismatch')
                try:
                    a,b=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                    row[skill]=score(skill,a,b)
                except ValueError:
                    row[skill]=None
                try:
                    row.update((wall if skill=='wall_run' else fall)(arena,v))
                except (ValueError,StopIteration,IndexError):
                    row[skill+'_diagnostic_missing']=True
    return out


def report(d):
    for k in ('wall_run','release','held','freefall','grid','sweep'):
        print(k, sum((r.get(k) or 0)>=.9 for r in d.values()),'missing',
              sum(r.get(k) is None for r in d.values()))
    for k in ('sign','scale','hold'):
        for val in sorted({r[k] for r in d.values()}):
            group=[r for r in d.values() if r[k]==val]
            print(k,val,len(group),*[round(median(v),3) if v else None
                  for metric in ('vz_held','vz_release','dz_release','wall_run')
                  for v in [[r[metric] for r in group if r.get(metric) is not None]]])
    print('failed',[(s,k,round(r.get(k) or 0,4)) for s,r in d.items()
                    for k in ('wall_run','freefall') if (r.get(k) or 0)<.9])


if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(collect(Path(sys.argv[1]),int(sys.argv[2])),allow_nan=False,indent=1))
    else:
        report(json.loads(Path(__file__).with_name('factor.json').read_bytes()))
