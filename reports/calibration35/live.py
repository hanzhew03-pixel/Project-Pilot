"""Nine new development groups. No formal inputs or training."""
import json,sys,math
from collections import Counter
from pathlib import Path
from statistics import mean
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'calibration27'))
from clock27 import order,l,o,metric


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    rows={}
    for batch,count in [(1,3),(2,6)]:
        prefix='dev35b'+str(batch)
        for i in range(1,count+1):
            sid=prefix+f'_s{i:02}'
            lines=(root/prefix/(sid+'.log')).read_text().splitlines()
            trials=l.parse_m90_log(lines)
            assert len(trials)==3
            row=rows[sid]={}
            gaps=Counter()
            for j,skill in enumerate(['wall_run','sprint_brake','freefall']):
                tid=sid+'_t'+str(j)
                stream=order(lines,tid)
                t=trials[prefix+'_m',tid]
                assert t['skill']==skill and t['t_end'] and stream
                f,e=t['frames'],t['events']
                gaps.update(round(60*(b.t-a.t)) for a,b in zip(f,f[1:]))
                for name in (['sprint','brake'] if j==1 else [skill]):
                    a,b=l.slice_and_replay_maneuver(arena,name,f,e)
                    x,y,method=o.paired(name,a,b)
                    r=row[name]=dict(score=round(metric(x,y),7),method=method)
                    if name=='wall_run':
                        c,d=l.slice_and_replay_maneuver(arena,name,f,e,replay_release=True)
                        assert a==c and b[:-1]==d[:-1] and b[-1].t==d[-1].t
                        ref=next(p for p in e if p.kind=='axis' and p.fwd<=.1)
                        assert abs(ref.t-next(v.t for v in f if v.wall_running)-b[-1].t)<1e-5
                        p,q,_=o.paired(name,c,d)
                        r.update(candidate=round(metric(p,q),7),
                                 xy=[round(math.hypot(*v.vel[:2])-math.hypot(*ref.vel[:2]),4) for v in (b[-1],d[-1])],
                                 z=[round(v.vel[2]-ref.vel[2],4) for v in (b[-1],d[-1])],
                                 distance=[round(v.record['distance']-x.record['distance'],5) for v in (y,q)])
                    else:
                        key={'sprint':'accel_time','brake':'stop_time','freefall':'duration'}[name]
                        r['delta_ms']=round((y.record[key]-x.record[key])*1000,3)
            row['ticks']=dict(gaps)
    return rows


if __name__=='__main__':
    rows=run(Path(sys.argv[1]))
    print(json.dumps(rows,indent=1,allow_nan=False))
