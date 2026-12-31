"""Compare wall dynamics variants on development-only tracks with identical inputs."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
from statistics import mean
from compare22 import l, replay
import substep11 as sub


def sweep(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    cfg=arena.cfg
    step=sub.wall_vertical_exact_step
    baseline=dict(cfg['level_wall'])
    results={}
    for n in (19,20,21,22):
        for path in sorted(root.glob(f'dev{n}b?/*.log')):
            trials=l.parse_m90_log(path.read_text(encoding='utf8').splitlines())
            row=results[path.stem]={}
            for trial in trials.values():
                skill=trial['skill']
                if skill not in ('wall_run','wall_kick'):
                    continue
                item=row[skill]={}
                for name,opts in (('baseline',{}),('end',{}),('sink60',{'sink':60}),
                                  ('fit',{'rise_decay':5.7,'sink':58.5}),
                                  ('velocity',{'rise_decay':7.,'rise_cutoff':138.}),
                                  ('ramp',{})):
                    cfg['wall_substep']['height_rule']='end' if name=='end' else 'trapezoid'
                    cfg['level_wall']={**baseline,**opts}
                    def ramp(vz,dt,rate,sink,cut,decay):
                        if cut is not None and decay is not None:
                            decay+=.01*max(0.,vz-cut)
                        return step(vz,dt,rate,sink,cut,decay)
                    with patch.object(sub,'wall_vertical_exact_step',ramp if name=='ramp' else step):
                        try:
                            item[name]=replay(arena,trial,skill)
                        except ValueError:
                            item[name]=None
    return results


def report(data):
    for skill in ('wall_run','wall_kick'):
        for n in ('19','20','21','22'):
            rows=[r[skill] for k,r in data.items() if k.startswith('dev'+n) and skill in r]
            if not rows:
                continue
            print(n,skill,len(rows))
            for name in rows[0]:
                ok=lambda v: v is not None and v[0]>=.9
                wins=sum(ok(r[name]) for r in rows)
                lost=sum(ok(r['baseline']) and not ok(r[name]) for r in rows)
                err=mean(abs(r[name][1]) for r in rows if r[name]) if skill=='wall_run' else 0.
                print(name,wins,lost,round(err,3))


if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(sweep(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        report(json.loads(Path(__file__).with_name('walls.json').read_bytes()))
