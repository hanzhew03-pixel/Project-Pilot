"""Sampling-only benchmark and freefall cadence audit. Never alter a gate."""
from segment import here, json, math, sys, Path
from statistics import mean
from fall import clocks, l
import re


def delay(ms,hz):
    if not math.isfinite(ms) or ms<0 or hz not in (10,20,60):
        raise ValueError('invalid sampling grid')
    return max(0.,math.ceil(ms*hz/1000-1e-10)*1000/hz-ms)


def grid():
    rows=json.loads((here.parent/'calibration36/timing.json').read_bytes())
    for skill in ('sprint','brake','freefall'):
        events=[r[skill]['sim_ms'] for r in rows.values()
                if r.get(skill,{}).get('sim_ms') is not None]
        print(skill,len(events))
        for hz in (10,20,60):
            d=[delay(t,hz) for t in events]
            print(hz,*[round(f(d),3) for f in (mean,max)])


def profile(rows):
    data=[r for group in rows.values() for r in group]
    if not data or any(len(r)!=4 or not all(math.isfinite(x) and x>0 for x in r) for r in data):
        raise ValueError('missing or invalid intervals')
    def stats(ms):
        return [round(x,4) for x in (1000/mean(ms),mean(ms),
                sorted(ms)[math.ceil(.95*len(ms))-1],max(ms))]
    return dict(pairs=len(data),script=stats([r[0]*1000/60 for r in data]),
                motion=stats([r[2]*1000/144 for r in data]),
                mismatch_ms=round(mean(abs(t/60-m/144)*1000 for t,n,m,g in data),4))


def inspect_frames(frames):
    if any(b.t<=a.t or b.seq!=a.seq+1 for a,b in zip(frames,frames[1:])):
        raise ValueError('frame sequence gap')
    unique=[]
    repeated=0
    for f in frames:
        if f.grounded or f.vel[2]>=-1:
            if unique:break
            continue
        if unique and f.vel[2]==unique[-1].vel[2] and f.pos[2]==unique[-1].pos[2]:
            repeated+=1
            continue
        unique.append(f)
    pairs=[clocks(a.vel[2],b.vel[2],b.pos[2]-a.pos[2],b.t-a.t)
           for a,b in zip(unique,unique[1:])]
    if not pairs:
        raise ValueError('too few distinct airborne states')
    return repeated,pairs


def inspect_log(path):
    if not re.fullmatch(r'dev[0-9]+b[0-9]+_s[0-9]+[.]log',path.name):
        raise ValueError('expected one development slice')
    trials=l.parse_m90_log(path.read_text(encoding='utf8').splitlines())
    fall,=[r for r in trials.values() if r['skill']=='freefall']
    return inspect_frames(fall['frames'])


if __name__=='__main__':
    if len(sys.argv)==1:
        grid()
        print(profile(json.loads((here/'fall.json').read_bytes())))
    else:
        for arg in sys.argv[1:]:
            repeated,pairs=inspect_log(Path(arg))
            print(Path(arg).stem,'repeated',repeated,profile({'sample':pairs}))
