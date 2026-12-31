"""Score only the four registered development batches. No training or manifest writes."""
import json
import math
from pathlib import Path
import sys
from compare22 import l, refine, score, crossing


def trial_score(a,b,skill):
    fn = l.gx.EXTRACTORS[skill]
    x,y=fn(a),fn(b)
    exact,match=l.motion_gate._exact_score(skill,x.record,y.record)
    direction=x.direction==y.direction
    return dict(score=float(exact),match=match,direction=direction,
                passed=bool(match and direction and exact>=l.motion_gate.MINIMUM),
                real=x.record,sim=y.record)


def checked_trials(path,job,prefix):
    tr=l.parse_m90_log(path.read_text(encoding='utf8').splitlines())
    if len(tr)!=len(job['order']) or set(job['order'])!=set(l.TRIAL_SLOTS):
        raise ValueError("incomplete trial set")
    by={}
    for i,slot in enumerate(job['order']):
        t=tr[prefix+'_m',job['session']+'_t'+str(i)]
        frames=t['frames']
        if (slot!=t['skill'] or t['t_start'] is None or t['t_end'] is None
                or len(frames)<4 or [f.seq for f in frames]!=list(range(1,len(frames)+1))
                or not t['t_start']<=frames[0].t<frames[-1].t<=t['t_end']+1e-6
                or any(a.t>=b.t for a,b in zip(frames,frames[1:]))):
            raise ValueError("inconsistent development trial")
        by[slot]=t
    return by


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for batch in range(1,5):
        prefix=f'dev22b{batch}'
        jobs=l.build_frozen_motion_90_plan('dryrun',seed=22000+batch,prefix=prefix)['plans'][:3]
        l.preflight_motion_origins(arena,jobs)
        for job in jobs:
            sid=job['session']
            trials=checked_trials(root/prefix/(sid+'.log'),job,prefix)
            row=out[sid]={}
            for skill in l.motion_gate.REQUIRED:
                v=trials['sprint_brake' if skill in ('sprint','brake') else skill]
                try:
                    a,b=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                    item=trial_score(a,b,skill)
                except ValueError as exc:
                    print(sid,skill,str(exc),file=sys.stderr)
                    row[skill]=dict(unverified=True,passed=False)
                    continue
                row[skill]=item
                if skill=='freefall':
                    x,y,ok=refine(a,b)
                    item['crossings']=[crossing(a),crossing(b)]
                    if ok:
                        item['diagnostic']=trial_score(x,y,skill)
    return out


def report(d):
    if len(d)!=12 or any(set(r)!=set(l.motion_gate.REQUIRED) for r in d.values()):
        raise ValueError('incomplete precheck')
    for diagnostic in (False,True):
        wins=0
        failures=[]
        for sid,row in d.items():
            joint=True
            for skill,v in row.items():
                obs=v.get('diagnostic',v) if diagnostic else v
                if not obs['passed']:
                    joint=False
                    failures.append((sid,skill,round(obs.get('score',-1),5)))
            wins+=joint
        print('sensitivity' if diagnostic else 'unchanged',wins,120-len(failures),failures)
    print('paired roots',sum('diagnostic' in r['freefall'] for r in d.values()))


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        report(json.loads(Path(__file__).with_name('precheck.json').read_bytes()))
