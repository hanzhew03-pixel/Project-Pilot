"""Compare signed vertical displacement at held frames and the scored endpoint."""
from contacts import HERE, l, Path, sys, json, ledger
from statistics import mean


def compare(frames, sim, segments=None):
    start = next(f for f in frames if f.wall_running)
    def residual(f, s):
        return (s.pos[2]-sim[0].pos[2]) - (f.pos[2]-start.pos[2])
    held = []
    prev, j = start, 0
    for f in frames:
        dt = f.t-start.t
        if not (f.wall_running and f.fwd>.5 and 0 < dt < sim[-1].t-1e-5):
            continue
        i = round(dt*60)
        if not 0 < i < len(sim)-1 or abs(sim[i].t-dt)>1e-5:
            raise ValueError('unmatched observation')
        held.append((i, residual(f,sim[i])))
        if segments is not None:
            phase = ("rise" if prev.vel[2]>0 and f.vel[2]>0 else
                     "sink" if prev.vel[2]<=0 and f.vel[2]<=0 else
                     "apex" if prev.vel[2]>0 else "other")
            delta = residual(f,sim[i])-residual(prev,sim[j])
            segments.append([phase,round(delta,5),round(sim[i].vel[2]-f.vel[2],5)])
        prev, j = f, i
    return held


def run(root):
    arena = l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT), l.DEFAULT_CANDIDATE_CONFIG)
    out = {}
    for sid, variants in ledger('wall.json').items():
        lines = (root/sid.split('_')[0]/(sid+'.log')).read_text(encoding='utf8').splitlines()
        tr, = [t for t in l.parse_m90_log(lines).values() if t['skill']=='wall_run']
        a,b = l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'])
        segments = []
        held = compare(tr['frames'], b, segments)
        x,y = l.gx.extract_wall_run(a), l.gx.extract_wall_run(b)
        dz = y.record['height_change']-x.record['height_change']
        if abs(dz-variants[0][3]) > 1e-6 or x.direction != y.direction:
            raise ValueError(sid)
        out[sid] = dict(segments=segments, held=[[k,round(v,5)] for k,v in held],
                        end=round(dz*x.direction['height_sign'],5))
    return out


def report(rows, scores):
    for miss in (True,False):
        group = {k:v for k,v in rows.items()
                 if ('height_change' in scores[k]['wall_run']['misses'])==miss}
        valid = [r for r in group.values() if r['held']]
        print(miss,len(group),len(valid))
        if miss:
            for k,r in group.items():
                print(k,r['held'][:1],r['held'][-1:],r['end'])
        for phase in ('rise','apex','sink','other'):
            seg = [s for r in valid for s in r['segments'] if s[0]==phase]
            if seg:
                print(phase,len(seg),*[round(mean(fn(s[i]) for s in seg),4)
                                        for i in (1,2) for fn in (float,abs)])
        print('MAE',*[round(mean(abs(r['held'][i][1]) for r in valid),4) for i in (0,-1)],
              round(mean(abs(r['end']) for r in valid),4))


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])), indent=1,allow_nan=False))
    else:
        report(*[json.loads((HERE/name).read_bytes()) for name in ('vertical.json','scores.json')])
