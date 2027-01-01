"""Development-only timing diagnostics. Never replace a score or a measured point."""
from pathlib import Path
import sys, math, json
from unittest.mock import patch
from statistics import mean
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'tools/headless_arena'))
import live_gate_runner11 as l
import observation22 as obs


def gap(lo,hi,t):
    if not (all(map(math.isfinite,[lo,hi,t])) and 0<=lo<hi and t>=0):
        raise ValueError("bad times")
    return t-lo if t<lo else t-hi if t>hi else 0.


def sample(arena,tr,skill):
    raw=arena.step
    dt=1/arena.cfg['hz']
    hits=[]
    speeds=[]
    def record(*args,**kwargs):
        raw(*args,**kwargs)
        t=len(speeds)*dt
        if skill=='freefall' and arena.floor_touch is not None:
            hits.append(t+arena.floor_touch['time'])
        if skill=='brake' and arena.ground_transition and arena.ground_transition[0]=='stop':
            hits.append(t+arena.ground_transition[1])
        speeds.append(math.hypot(*arena.vel[:2]))
    with patch.object(arena,'step',record):
        a,b=l.slice_and_replay_maneuver(arena,skill,tr['frames'],tr['events'])
    x,y,method=obs.paired(skill,a,b)
    score,events=l.motion_gate._exact_score(skill,x.record,y.record)
    assert events and x.direction==y.direction
    if skill=='sprint':
        threshold=.99*max(speeds)
        i=next(i for i,v in enumerate(speeds) if v>=threshold)
        prev=speeds[i-1] if i else math.hypot(*b[0].vel[:2])
        assert prev<threshold
        hits.append((i+(threshold-prev)/(speeds[i]-prev))*dt)
    ref=.99*max(math.hypot(*s.vel[:2]) for s in a)
    def after(s):
        v=math.hypot(*s.vel[:2])
        if skill=='freefall':return s.grounded
        if skill=='brake':return v<=.001
        return v>=ref
    j=next(j for j,s in enumerate(a) if after(s))
    assert j>0
    lo,hi=a[j-1].t-a[0].t,a[j].t-a[0].t
    key={'freefall':'duration','sprint':'accel_time','brake':'stop_time'}[skill]
    row=dict(method=method,score=round(float(score),8),passed=bool(score>=.9),
             delta_ms=round(1000*(y.record[key]-x.record[key]),4),
             bracket_ms=[round(1000*k,4) for k in (lo,hi)],
             sim_ms=round(1000*hits[0],4) if hits else None,
             gap_ms=round(1000*gap(lo,hi,hits[0]),4) if hits else None)
    if skill=='brake':
        row['distance_error_hu']=round(y.record['stop_distance']-x.record['stop_distance'],4)
    return row


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for n,sizes in [(19,[3]*6),(20,[3]*4),(21,[12]*3),(22,[3]*4),(23,[3]*4),(27,[3,6,6]),(35,[3,6])]:
        for batch,size in enumerate(sizes,1):
            pre=f'dev{n}b{batch}'
            for i in range(1,size+1):
                sid=f'{pre}_s{i:02}'
                lines=(root/pre/(sid+'.log')).read_text(encoding='utf8').splitlines()
                trials=list(l.parse_m90_log(lines).values())
                out[sid]={}
                for skill in (['freefall'] if n==21 else ['sprint','brake','freefall']):
                    tr,=[t for t in trials if t['skill']==('freefall' if skill=='freefall' else 'sprint_brake')]
                    try:
                        out[sid][skill]=sample(arena,tr,skill)
                    except ValueError as exc:
                        if (sid,skill)!=('dev21b2_s03','freefall'):raise ValueError((sid,skill)) from exc
                        out[sid][skill]=dict(unverified=True)
                        print(sid,str(exc),file=sys.stderr)
    return out


def report(rows):
    for key in ['sprint','brake','freefall']:
        valid={k:v[key] for k,v in rows.items() if key in v and 'score' in v[key]}
        print('no time',[k for k,r in valid.items() if r['sim_ms'] is None])
        valid={k:r for k,r in valid.items() if r['sim_ms'] is not None}
        failures={k:r for k,r in valid.items() if not r['passed']}
        print(key,len(valid),'fail',len(failures),'outside',sum(bool(r['gap_ms']) for r in valid.values()),
              'MAE ms',*[round(mean(abs(r[col]) for r in valid.values()),3) for col in ('delta_ms','gap_ms')])
        for k,r in failures.items():
            print(k,r['delta_ms'],r['bracket_ms'],r['sim_ms'],r['gap_ms'],r.get('distance_error_hu',''))


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        report(json.loads((here/'timing.json').read_bytes()))
