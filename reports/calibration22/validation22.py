"""Full, unfiltered development comparison. Reject missing trial IDs."""
import json
import sys
from pathlib import Path
from precheck22 import l,checked_trials
from observation22 import paired


def run(root,series):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for n in series:
        if n not in (19,20,21,22,23):
            raise ValueError("development only")
        for i in range(1,{19:6,20:4,21:3,22:4,23:4}[n]+1):
            prefix=f'dev{n}b{i}'
            jobs=l.build_frozen_motion_90_plan('dryrun',seed=n*1000+i,prefix=prefix)['plans']
            for job in jobs[:12 if n==21 else 3]:
                sid=job['session']
                path=root/prefix/(sid+'.log')
                if n==21:
                    trials={t['skill']:t for t in l.parse_m90_log(path.read_text(encoding='utf8').splitlines()).values()}
                    if set(trials)!={'wall_run','freefall'}:
                        raise ValueError('wrong slots')
                else:
                    trials=checked_trials(path,job,prefix)
                row=out[sid]={}
                for skill in trials if n==21 else l.motion_gate.REQUIRED:
                    v=trials['sprint_brake' if skill in ('sprint','brake') else skill]
                    try:
                        a,b=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                        fn=l.gx.EXTRACTORS[skill]
                        old=fn(a),fn(b)
                    except ValueError:
                        row[skill]={'method':'unverified','before':None,'after':None}
                        continue
                    x,y,mode=paired(skill,a,b)
                    def compare(u,v):
                        s,match=l.motion_gate._exact_score(skill,u.record,v.record)
                        return float(s) if match and u.direction==v.direction else 0.
                    row[skill]=dict(method=mode,before=compare(*old),after=compare(x,y))
    return out


def report(data):
    for n in (19,20,21,22,23):
        rows={k:v for k,v in data.items() if k.startswith(f'dev{n}b')}
        if not rows:
            continue
        print(n,len(rows))
        for side in ('before','after'):
            failed=[(k,s) for k,r in rows.items() for s,q in r.items() if (q[side] or 0)<.9]
            print(side,'items',sum(map(len,rows.values()))-len(failed),'groups',len(rows)-len(set(k for k,s in failed)),
                  'failed',failed if n!=21 else len(failed))
        print('regressions',[(k,s) for k,r in rows.items() for s,q in r.items() if (q['before'] or 0)>=.9>(q['after'] or 0)])


if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(run(Path(sys.argv[1]),list(map(int,sys.argv[2:]))),indent=1,allow_nan=False))
    else:
        for file in ('development.json','confirmation.json'):
            p=Path(__file__).with_name(file)
            if p.exists():
                report(json.loads(p.read_bytes()))
