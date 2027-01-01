"""Paired development replay. No game control. Q is never merged with F."""
from pathlib import Path
import sys,json,math
from collections import defaultdict

here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parent/('calibration'+n)) for n in ('37','38','36')]
from baseline import l,measure,BASIC
from cadence import inspect_frames,profile


def decode(lines,run):
    seq=0
    previous={}
    repeats=defaultdict(int)
    counts=defaultdict(int)
    active=None
    regular,probe=[],[]
    for line in lines:
        if '[SCRIPT SV] [info] PP39 Q ' in line:
            p=line.split('[SCRIPT SV] [info] PP39 ',1)[1].split()
            seq+=1
            if (len(p)!=23 or p[1]!=run or p[2]!=active or int(p[3])!=seq
                    or not all(math.isfinite(float(x)) for x in p[4:])
                    or any(x not in ('0','1') for x in p[15:22])):
                raise ValueError('bad side record')
            last=previous.get(active)
            if last and last[4]==p[4]:
                if last[5:]!=p[5:]:
                    raise ValueError('distinct states or intervening event at same timestamp')
                repeats[active]+=1
                continue
            previous[active]=p
            counts[active]+=1
            probe.append('PP_M90 F '+' '.join(p[1:3]+[str(counts[active])]+p[4:]))
        elif '[SCRIPT SV] [info] PP_M90 ' in line:
            p=line.split('[SCRIPT SV] [info] PP_M90 ',1)[1].split()
            if p[1]!=run:raise ValueError('wrong run')
            if p[0]=='T':
                active=p[2] if p[4]=='start' else None
            regular.append(line)
            if p[0]!='F':probe.append(line)
    if active or not seq:raise ValueError('incomplete batch')
    side=l.parse_m90_log(probe)
    for (_,tid),tr in side.items():
        tr["duplicates"]=repeats[tid]
    return l.parse_m90_log(regular),side


def acceleration(tr,cfg):
    from curve import distance_at_speed
    speed=lambda f:math.hypot(*f.vel[:2])
    press=next(e for e in tr['events'] if e.kind=='axis' and e.fwd>0)
    frames=tr['frames']
    peak=next(i for i,f in enumerate(frames) if speed(f)>=.99*cfg['sprint'])
    origin=next(f for f in frames if speed(f)<=.001)
    moving=[f for f in frames[:peak] if speed(f)>.001]
    same=[speed(f) for f in frames if f.t==press.t]
    return dict(press=round(speed(press),4),same=[round(x,4) for x in same],
                peak_ms=round(1000*(frames[peak].t-press.t),4),
                errors=[round(distance_at_speed(speed(f),cfg['start_accel'],cfg['start_hz'])
                              -math.dist(origin.pos[:2],f.pos[:2]),5) for f in moving])


def stats(frames):
    intervals=[round((b.t-a.t)*60) for a,b in zip(frames,frames[1:])]
    if not intervals or min(intervals)<=0:raise ValueError('clock')
    return dict(count=len(frames),ticks=intervals)


def run(root,batches):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for batch in batches:
        prefix='dev39b'+batch
        d=root/prefix
        attempt,=d.glob('*.attempt')
        meta=json.loads(attempt.read_bytes())
        if meta['run']!=prefix+'_m' or meta['jobs']!=[prefix+f'_s{i:02}' for i in (1,2,3)]:
            raise ValueError('wrong batch')
        with Path(meta['source']).open(encoding='utf8',errors='replace') as f:
            channels=decode(f,meta['run'])
        for sid in meta['jobs']:
            out[sid]={}
            for name,ch in zip(('F','Q'),channels):
                row=out[sid][name]=dict(timing={},scores={})
                trials={}
                for i,skill in enumerate(('wall_run','sprint_brake','freefall')):
                    tr=ch[meta['run'],sid+'_t'+str(i)]
                    frames=tr['frames']
                    if tr['skill']!=skill or not tr['t_start']<=frames[0].t<frames[-1].t<=tr['t_end']:
                        raise ValueError('bad window')
                    trials[skill]=tr
                    row['timing'][skill]=dict(stats(frames),duplicates=tr.get('duplicates',0))
                row['acceleration']=acceleration(trials['sprint_brake'],arena.cfg)
                for skill in BASIC:
                    tr=trials['sprint_brake' if skill in BASIC[:2] else skill]
                    row['scores'][skill]=measure(arena,tr,skill)
                row['repeated'],row['fall']=inspect_frames(trials['freefall']['frames'])
    return out


def report(rows):
    for batch in ('1','2','3'):
        for name in ('F','Q'):
            group={k:r[name] for k,r in rows.items() if k.startswith('dev39b'+batch)}
            if not group:continue
            windows=[w for r in group.values() for w in r['timing'].values()]
            ticks=[v for w in windows for v in w['ticks']]
            print(batch,name,sum(w['count'] for w in windows),round(60*len(ticks)/sum(ticks),3),
                  'p95/max',sorted(ticks)[math.ceil(.95*len(ticks))-1],max(ticks),
                  'duplicates',sum(w['duplicates'] for w in windows))
            fall={k:r['fall'] for k,r in group.items() if 'fall' in r}
            if fall:print(profile(fall))
            for k,r in group.items():
                print(k,*[round(v.get('score',-1),4) for v in r['scores'].values()],
                      [v['misses'] for v in r['scores'].values() if v.get('misses')])


if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(run(Path(sys.argv[1]),sys.argv[2:]),allow_nan=False))
    else:report(json.loads((here/'results.json').read_bytes()))
