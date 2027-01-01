"""Pair the frozen path and the input-edge candidate on development data."""
import sys, json, math, re
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'tools/headless_arena'))
import live_gate_runner11 as l


def evaluate(arena,tr,enabled):
    a,b=l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'],replay_release=enabled)
    x,y=map(l.gx.extract_wall_run,(a,b))
    score,event=l.motion_gate._exact_score(x.skill,x.record,y.record)
    assert event and x.direction==y.direction
    f=next(x for x in tr['frames'] if x.wall_running)
    e=next(e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f.t+.15)
    assert abs(e.t-f.t-(b[-1].t-b[0].t))<=1.e-5
    return [float(score),math.hypot(*b[-1].vel[:2])-math.hypot(*e.vel[:2]),
            y.record['distance']-x.record['distance'],
            y.record['height_change']-x.record['height_change'],b[-1].vel[2]-e.vel[2]],b


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    groups=json.loads((HERE.parent/'calibration27/split.json').read_bytes())
    out={}
    for group in groups.values():
        for sid,ref in group.items():
            if not re.fullmatch(r'dev(?:19|2[01237])b[0-9]+_s[0-9]+',sid):
                raise ValueError(sid)
            path=root/sid.split('_')[0]/(sid+'.log')
            tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
            a,old=evaluate(arena,tr,False)
            b,new=evaluate(arena,tr,True)
            assert old[:-1]==new[:-1] and old[-1].t==new[-1].t
            out[sid]=[a,b]
            if max(abs(x-y) for pair,prior in zip(out[sid],ref) for x,y in zip(pair,prior))>1e-6:
                print('mismatch',sid,a,b,ref,file=sys.stderr)
                raise ValueError(sid)
    return out


if __name__=='__main__':
    data=run(Path(sys.argv[1]))
    for label,prefix in [('fit',('dev19','dev20')),('comparison',('dev21','dev22','dev23')),('confirmation',('dev27',)),('all',('dev',))]:
        rows=[v for k,v in data.items() if k.startswith(prefix)]
        print(label,len(rows),'regressions',sum(a[0]>=.9>b[0] for a,b in rows))
        for seq in zip(*rows):
            print(sum(r[0]>=.9 for r in seq),*[round(mean(abs(r[j]) for r in seq),4) for j in range(1,5)])
