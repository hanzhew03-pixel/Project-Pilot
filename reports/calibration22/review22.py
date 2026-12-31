"""Offline full replay and independent audit for the registered dev22/dev23 only."""
from pathlib import Path
import json
import sys

from precheck22 import checked_trials,l
from observation22 import paired


def review(root,series):
    if series not in (22,23):
        raise ValueError("not a registered development series")
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for i in range(1,5):
        prefix=f'dev{series}b{i}'
        jobs=l.build_frozen_motion_90_plan('dryrun',seed=series*1000+i,prefix=prefix)['plans'][:3]
        l.preflight_motion_origins(arena,jobs)
        for job in jobs:
            sid=job['session']
            path=root/prefix/(sid+'.log')
            trials=checked_trials(path,job,prefix)
            real,sim={},{}
            for skill in l.motion_gate.REQUIRED:
                tr=trials['sprint_brake' if skill in ('sprint','brake') else skill]
                real[skill],sim[skill]=l.slice_and_replay_maneuver(arena,skill,tr['frames'],tr['events'])
            row,audit=l.gx.build_session_row(sid,prefix,'development22',real,sim,
                                              origin='development',independent=False)
            scores={}
            details={}
            for skill in l.motion_gate.REQUIRED:
                a,b,method=paired(skill,real[skill],sim[skill])
                before=row['pairs'][skill]
                after=l.gx.pair_with_direction_check(a,b)
                scores[skill]={'method':method}
                for kind,values,direction in (
                    ('before',before,audit['per_skill'][skill]['direction_ok']),
                    ('after',after['pair'],after['direction_ok'])):
                    num,events=l.motion_gate._exact_score(skill,values['real'],values['sim'])
                    scores[skill][kind]=float(num) if events and direction else 0.
                if method!='unchanged':
                    details[skill]=dict(original=before,alternative=after['pair'],method=method)
            out[sid]=dict(scores=scores,details=details)
    return out


def verify(result, ledger):
    if set(result)!=set(ledger) or len(result)!=12:
        raise ValueError('wrong batch membership')
    for sid,r in result.items():
        if r['scores']!=ledger[sid] or r['scores'].keys()!=l.motion_gate.REQUIRED.keys():
            raise ValueError('ledger mismatch: '+sid)


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    series=int(sys.argv[2])
    data=review(Path(sys.argv[1]),series)
    path=here/('development.json' if series==22 else 'confirmation.json')
    ledger={s:r for s,r in json.loads(path.read_bytes()).items() if s.startswith(f'dev{series}b')}
    verify(data,ledger)
    print(json.dumps({s:r['details'] for s,r in data.items()},indent=1,allow_nan=False))
