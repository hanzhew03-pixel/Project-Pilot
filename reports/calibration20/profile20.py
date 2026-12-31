from pathlib import Path
import sys,json,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/headless_arena'))
import live_gate_runner11 as l
arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
out={}
for n in (19,20):
 for f in sorted(Path(sys.argv[1]).glob(f'dev{n}b?/*.log')):
    trial,=[v for v in l.parse_m90_log(f.read_text().splitlines()).values() if v['skill']=='wall_run']
    a,b=l.slice_and_replay_maneuver(arena,'wall_run',trial['frames'],trial['events'])
    obs=[]
    for p in a:
        if p.wall_normal is None:continue
        s=min(b,key=lambda x:abs(x.t-p.t))
        if abs(s.t-p.t)>.00005:continue
        obs.append([round(p.t,5),round(s.pos[2]-p.pos[2],5),round(s.vel[2]-p.vel[2],5)])
    out[f.stem]=obs
 q=[r for k,r in out.items() if k.startswith('dev'+str(n))]
 print(n, len(q),min(map(len,q)),[(i,round(statistics.median(r[i][1] for r in q),3),round(statistics.median(r[i][2] for r in q),3)) for i in (0,1,2,3,-1)], file=sys.stderr)

print(json.dumps(out,indent=1))
