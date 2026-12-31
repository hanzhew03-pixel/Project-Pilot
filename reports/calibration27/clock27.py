"""Development-only audit. Clocks are not interchangeable. No input or writes."""
import sys,json,math
from pathlib import Path
from collections import Counter
from statistics import mean
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration26'))
from diagnose26 import l,o,metric
from wall26 import coast_once


def order(lines,tid):
    rows=[s.split('[SCRIPT SV] [info] PP_M90 ',1)[1].split() for s in lines if '[SCRIPT SV] [info] PP_M90 ' in s]
    stream=[r for r in rows if r[2]==tid and r[0] in ('F','A','E')]
    if not stream or [int(r[-1]) for r in stream]!=list(range(1,len(stream)+1)):
        raise ValueError('missing or duplicate ordinal')
    frames=[r for r in stream if r[0]=='F']
    if [int(r[3]) for r in frames]!=list(range(1,len(frames)+1)):
        raise ValueError('frame sequence')
    return stream


def audit(arena,path):
    lines=path.read_text().splitlines()
    trials=l.parse_m90_log(lines)
    out={}
    for i,skill in enumerate(('wall_run','sprint_brake','freefall')):
        tid=path.stem+'_t'+str(i)
        stream=order(lines,tid)
        tr=trials[path.parent.name+'_m',tid]
        if tr['skill']!=skill or tr['t_end'] is None:
            raise ValueError(skill)
        frames=tr['frames']
        gaps=[round((y.t-x.t)*60) for x,y in zip(frames,frames[1:])]
        out[skill+'_gaps']=dict(Counter(gaps))
        for action in (('sprint','brake') if i==1 else (skill,)):
            a,b=l.slice_and_replay_maneuver(arena,action,frames,tr['events'])
            x,y,m=o.paired(action,a,b)
            out[action]=metric(x,y)
            if action=='freefall':
                out['fall_method']=m
            if action=='brake':
                out['stop_ms']=1000*(y.record['stop_time']-x.record['stop_time'])
            if action=='sprint':
                out['accel_ms']=1000*(y.record['accel_time']-x.record['accel_time'])
        if i!=0:
            continue
        axis,=[r for r in stream if r[0]=='A' and float(r[4])<=.1]
        time=float(axis[3])
        from phase27 import phase
        release,=[e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1]
        out['phase']=phase(frames,release,arena.cfg)
        out['height_abs_error']=y.record['height_change']-x.record['height_change']
        prev=[r for r in stream if r[0]=='F' and int(r[-1])<int(axis[-1])][-1]
        nxt=next(r for r in stream if r[0]=='F' and int(r[-1])>int(axis[-1]))
        def long(r):
            return float(r[7 if r[0]=='A' else 6])
        out.update(before_ms=1000*(time-float(prev[4])),after_ms=1000*(float(nxt[4])-time),
                   to_next_hu=abs(long(nxt)-long(axis)),prior_input=float(prev[13]),next_input=float(nxt[13]),
                   end_error=y.record['distance']-x.record['distance'])
        f=next(f for f in frames if f.wall_running)
        last=next(z for z in frames if z.seq==int(prev[3]))
        def err(z):
            sim=min(b,key=lambda q:abs(q.t-b[0].t-(z.t-f.t)))
            if abs(sim.t-b[0].t-(z.t-f.t))>.0001:
                raise ValueError('misaligned frame')
            return math.dist(b[0].pos[:2],sim.pos[:2])-math.dist(f.pos[:2],z.pos[:2])
        out['prior_error']=err(last)
        out['first_ms']=1000*(f.t-frames[0].t)
        out['first_v']=math.hypot(*f.vel[:2])
        out['base_profile']=[]
        for z in frames:
            if f.t+.05<=z.t<time-.5/60:
                sim=min(b,key=lambda q:abs(q.t-b[0].t-(z.t-f.t)))
                out['base_profile'].append(math.hypot(*sim.vel[:2])-math.hypot(*z.vel[:2]))
        out['coast_profile']=[e for t,e in coast_once(arena,tr,False)]
        if len(out['base_profile'])!=len(out['coast_profile']):
            raise ValueError('profile grid')
        out['coast_score']=coast_once(arena,tr,True)['score']
    return out


if __name__=='__main__':
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    rows={}
    for batch in sys.argv[2:]:
        if batch not in ('1','2','3'):
            raise ValueError('development only')
        prefix='dev27b'+batch
        for i in range(1,4 if batch=='1' else 7):
            sid=prefix+f'_s{i:02}'
            rows[sid]=audit(arena,Path(sys.argv[1])/prefix/(sid+'.log'))
    print(json.dumps(rows,indent=1,allow_nan=False))
