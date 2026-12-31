"""Same duration, terminal step substitution. Offline diagnostic only."""
from endpoint27 import l,here,patch,math,mean,json,sys,Path
from diagnose26 import metric
import substep11


def terminal_span(span,rate):
    if not math.isfinite(span) or span<=0 or not math.isfinite(rate) or rate<=0:
        raise ValueError('invalid clock')
    return span-max(0,math.ceil(span*rate-1e-8)-1)/rate


def compare(arena,tr):
    original=l._run_60hz_causal_arena
    step=substep11.wall_step_substep
    count=0
    def trial(*args,**kw):
        span=len(kw['schedule'])/arena.cfg['hz']
        def split(v,z,target,dt,cfg,**options):
            nonlocal count
            age=options['wall_age']
            if abs(age+dt-span)>1e-7:
                return step(v,z,target,dt,cfg,**options)
            count+=1
            tail=terminal_span(span,cfg['wall_substep']['rate'])
            x,h,u,w,t,hit,state=step(v,z,target,dt-tail,cfg,**options)
            if hit or abs(state.rem)>1e-8:
                raise ValueError('unexpected phase')
            options.update(wall_age=age+t,state=state)
            dx,dh,u,w,r,hit,state=step(u,w,0.,tail,cfg,**options)
            return x+dx,h+dh,u,w,t+r,hit,state
        with patch.object(substep11,'wall_step_substep',split):
            return original(*args,**kw)
    def run():
        a,b=l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'])
        x,y=map(l.gx.extract_wall_run,(a,b))
        f=next(x for x in tr['frames'] if x.wall_running)
        e=next(e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f.t+.15)
        if abs(e.t-f.t-(b[-1].t-b[0].t))>.0001:
            raise ValueError('release timing')
        return [metric(x,y),math.hypot(*b[-1].vel[:2])-math.hypot(*e.vel[:2]),
                y.record['distance']-x.record['distance'],y.record['height_change']-x.record['height_change'],
                b[-1].vel[2]-e.vel[2]]
    baseline=run()
    with patch.object(l,'_run_60hz_causal_arena',trial):
        candidate=run()
    if count!=1:
        raise ValueError('terminal call count')
    return baseline,candidate
def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for group,src in [('old',here.parent/'calibration26'),('new',here)]:
        rows=out[group]={}
        for sid in json.loads((src/'results.json').read_text()):
            if not sid.startswith(('dev19b','dev20b','dev21b','dev22b','dev23b','dev27b')):
                raise ValueError('development only')
            path=root/sid.split('_')[0]/(sid+'.log')
            tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
            rows[sid]=compare(arena,tr)
        for i in range(2):
            print(group,i,len(rows),sum(r[i][0]>=.9 for r in rows.values()),sum(r[0][0]>=.9>r[1][0] for r in rows.values()),*[round(mean(abs(r[i][j]) for r in rows.values()),4) for j in range(1,5)],file=sys.stderr)
    return out


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
