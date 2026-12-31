"""Use the existing release transition in an extra simulation call. No scoring changes."""
import sys,json,math
from pathlib import Path
from statistics import mean
from clock27 import l
from unittest.mock import patch
from release27 import here


def compare(arena,tr):
    original=l._run_60hz_causal_arena
    def extra(*args,**kw):
        s=kw['schedule']
        kw['schedule']=[*s,dict(s[-1],t_rel=s[-1]['t_rel']+1/arena.cfg['hz'],fwd=0.,right=0.)]
        return original(*args,**kw)[:-1]
    with patch.object(l,'_run_60hz_causal_arena',extra):
        a,b=l.slice_and_replay_maneuver(arena,'wall_run',tr['frames'],tr['events'])
    edge=arena.wall_transition
    if not edge or edge['kind']!='release':
        raise ValueError('no release')
    f=next(x for x in tr['frames'] if x.wall_running)
    release=next(e for e in tr['events'] if e.kind=='axis' and e.fwd<=.1 and e.t>f.t+.15)
    def residual(pos,vel):
        return [math.hypot(*vel[:2])-math.hypot(*release.vel[:2]),
                math.dist(pos[:2],f.pos[:2])-math.dist(release.pos[:2],f.pos[:2]),
                float(pos[2]-release.pos[2]),float(vel[2]-release.vel[2])]
    return [residual(edge[p+'_feet'],edge[p+'_vel']) for p in ('pre','post_idle')]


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
            print(group,i,len(rows),*[round(mean(abs(r[i][j]) for r in rows.values()),4) for j in range(4)],file=sys.stderr)
    return out


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
