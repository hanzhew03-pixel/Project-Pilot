"""Wall-run sampling diagnostic. No simulation timing adjustments."""
import json
import math
from pathlib import Path
from statistics import median
import sys
from timing20 import runner


def segment(a, b):
    dt = b.t-a.t
    u = math.hypot(*a.vel[:2])
    v = math.hypot(*b.vel[:2])
    if not dt > 0 or min(u,v) <= 0:
        raise ValueError('invalid span')
    distance = math.dist(a.pos[:2], b.pos[:2])
    offset = 2*distance/(u+v)-dt
    vz = (a.vel[2]+b.vel[2])/2
    dz = b.pos[2]-a.pos[2]
    return dict(dt=dt, horizontal_offset=offset, vertical_residual=dz-vz*dt,
                vertical_after=dz-vz*(dt+offset))


def analyze(trial):
    wall = [f for f in trial['frames'] if f.wall_running]
    if not wall:
        return None
    release = next((e for e in trial['events'] if e.kind == 'axis'
                    and e.t > wall[0].t+.15 and e.fwd <= .1), None)
    if release is None:
        return None
    prev = [f for f in wall if f.t < release.t-1e-5]
    if len(prev) < 2 or prev[-2].seq+1 != prev[-1].seq:
        return None
    same = any(abs(f.t-release.t)<=1e-5 for f in wall)
    return dict(same_time=same, frames=segment(prev[-2],prev[-1]),
                axis=segment(prev[-1],release))


def collect(root, series):
    out = {}
    for i in range(1, 7 if series==19 else 5):
        for j in range(1,4):
            prefix = f'dev{series}b{i}'
            sid = f'{prefix}_s{j:02d}'
            log = root/prefix/(sid+'.log')
            trials = runner.parse_m90_log(log.read_text(encoding='utf8').splitlines())
            trial, = [v for (run,tid),v in trials.items() if run==prefix+'_m'
                      and tid.startswith(sid+'_t') and v['skill']=='wall_run']
            out[sid] = analyze(trial)
    return out


def report(data):
    for series in (19,20):
        subset = [v for k,v in data.items() if k.startswith(f'dev{series}') and v]
        print(series, len(subset), 'coincident',sum(v['same_time'] for v in subset))
        for s in ('frames','axis'):
            print(s,'median absolute residuals (ms, HU, HU)',
                  [round(median(abs(v[s][k])*scale for v in subset),4)
                   for k,scale in [('horizontal_offset',1000),('vertical_residual',1),('vertical_after',1)]])


if __name__ == '__main__':
    if len(sys.argv)==2:
        print(json.dumps({k:v for n in (19,20) for k,v in collect(Path(sys.argv[1]),n).items()},
                         indent=1,allow_nan=False))
    else:
        report(json.loads(Path(__file__).with_name('clock.json').read_bytes()))
