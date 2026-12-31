"""Development replays only. Validate all old records and the opt-in session path."""
from pathlib import Path
import sys
import json
from collections import Counter

prev=Path(__file__).resolve().parents[1]/'calibration22'
sys.path.insert(0,str(prev))
from validation22 import run
from precheck22 import checked_trials,l


def verify(root):
    expected={}
    for filename in ('development.json','confirmation.json'):
        expected.update(json.loads((prev/filename).read_bytes()))
    actual=run(root,[19,20,21,22,23])
    if actual!=expected or sum(map(len,actual.values()))!=612:
        raise ValueError("development ledger changed")
    print("unchanged: 612")
    counts=Counter()
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    for n in (19,20,22,23):
        for i in range(1,7 if n==19 else 5):
            prefix=f'dev{n}b{i}'
            for j in l.build_frozen_motion_90_plan('dryrun',seed=n*1000+i,prefix=prefix)['plans'][:3]:
                sid=j['session']
                trials=checked_trials(root/prefix/(sid+'.log'),j,prefix)
                real,sim={},{}
                for skill in l.motion_gate.REQUIRED:
                    v=trials['sprint_brake' if skill in ('brake','sprint') else skill]
                    real[skill],sim[skill]=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                for method,key in [('original','before'),('observation22','after')]:
                    row,audit=l.gx.build_session_row(sid,prefix,'development',real,sim,
                            origin='development',independent=False,observation=method)
                    for skill,r in audit['per_skill'].items():
                        stored=expected[sid][skill]
                        pair=row['pairs'][skill]
                        val,match=l.motion_gate._exact_score(skill,pair['real'],pair['sim'])
                        if (float(val) if match and r['direction_ok'] else 0.)!=stored[key]:
                            raise ValueError((sid,skill,'score'))
                        if key=='after':
                            if r['method']!=stored['method']:
                                raise ValueError((sid,skill,'method'))
                            counts[r['method']]+=1
    print(counts)


if __name__=='__main__':
    verify(Path(sys.argv[1]))
