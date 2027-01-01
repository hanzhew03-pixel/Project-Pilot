"""No formal sessions. Same ten motions and existing gate on both paths."""
from replay import HERE, l, sys, Path, json
sys.path.insert(0,str(HERE.parent/'calibration22'))
from precheck22 import checked_trials, trial_score
from observation22 import paired


def check(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for n in (19,20,22,23):
        for i in range(1,7 if n==19 else 5):
            prefix=f'dev{n}b{i}'
            jobs=l.build_frozen_motion_90_plan('dryrun',seed=n*1000+i,prefix=prefix)['plans']
            for job in jobs[:3]:
                sid=job['session']
                trials=checked_trials(root/prefix/(sid+'.log'),job,prefix)
                row=out[sid]={}
                for skill in l.motion_gate.REQUIRED:
                    v=trials['sprint_brake' if skill in ('sprint','brake') else skill]
                    a,b=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                    c,d=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'],replay_release=True)
                    assert a==c and (skill=='wall_run' or b==d), (sid,skill)
                    x,y=trial_score(a,b,skill),trial_score(c,d,skill)
                    p,q,method=paired(skill,c,d)
                    score,match=l.motion_gate._exact_score(skill,p.record,q.record)
                    diagnostic=bool(match and p.direction==q.direction and score>=l.motion_gate.MINIMUM)
                    row[skill]=[x['score'],y['score'],x['passed'],y['passed'],diagnostic]
    assert len(out)==54 and all(len(row)==10 for row in out.values())
    return out


if __name__=='__main__':
    rows=check(Path(sys.argv[1]))
    for i in (2,3,4):
        print({2:'baseline',3:'release',4:'release plus offline measurement only'}[i])
        print('joint',sum(all(r[i] for r in row.values()) for row in rows.values()))
        print({s:sum(row[s][i] for row in rows.values()) for s in l.motion_gate.REQUIRED})
    print('regressions',sum(r[2] and not r[3] for row in rows.values() for r in row.values()))
    print('failures',[(k,s,round(r[1],4)) for k,row in rows.items() for s,r in row.items() if not r[3]])
