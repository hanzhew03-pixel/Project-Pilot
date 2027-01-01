"""Frozen default input path, round 25 paired scoring. Development only."""
from contacts import HERE, ledger, l, json, sys, Path
from fractions import Fraction
from collections import Counter
import observation22
sys.path.insert(0, str(HERE.parent/'calibration22'))
from precheck22 import checked_trials

BASIC = ('sprint', 'brake', 'freefall', 'wall_run')


def measure(arena, tr, skill):
    a, b = l.slice_and_replay_maneuver(arena, skill, tr['frames'], tr['events'])
    x, y, mode = observation22.paired(skill, a, b)
    score, match = l.motion_gate._exact_score(skill, x.record, y.record)
    if not match or x.direction != y.direction:
        raise ValueError('event or direction mismatch')
    misses = {}
    for key in l.motion_gate.REQUIRED[skill]:
        u, v = x.record[key], y.record[key]
        ref, sim = Fraction(str(u)), Fraction(str(v))
        if abs(sim-ref) > ref*(1-l.motion_gate.MINIMUM):
            misses[key] = [round(u, 5), round(v, 5)]
    if bool(misses) != (score < l.motion_gate.MINIMUM):
        raise ValueError('scalar mismatch')
    return dict(score=round(float(score), 8), mode=mode, misses=misses)


def run(root):
    arena = l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT), l.DEFAULT_CANDIDATE_CONFIG)
    out = {}
    for n in (19, 20, 22, 23):
        for i in range(1, 7 if n == 19 else 5):
            prefix = f'dev{n}b{i}'
            jobs = l.build_frozen_motion_90_plan('dryrun', seed=n*1000+i, prefix=prefix)['plans']
            for job in jobs[:3]:
                sid = job['session']
                trials = checked_trials(root/prefix/(sid+'.log'), job, prefix)
                out[sid] = {s: measure(arena, trials['sprint_brake' if s in BASIC[:2] else s], s)
                            for s in l.motion_gate.REQUIRED}
    for sid in ledger('wall.json'):
        if sid in out:
            continue
        lines = (root/sid.split('_')[0]/(sid+'.log')).read_text(encoding='utf8').splitlines()
        tr, = [t for t in l.parse_m90_log(lines).values() if t['skill']=='wall_run']
        out[sid] = {'wall_run': measure(arena, tr, 'wall_run')}
    return out


def report(rows):
    timing, walls = ledger('timing.json'), ledger('wall.json')
    if set(rows) != set(walls):
        raise ValueError('coverage')
    totals = Counter()
    for sid, row in rows.items():
        full = sid.startswith(('dev19','dev20','dev22','dev23'))
        if set(row) != (set(l.motion_gate.REQUIRED) if full else {'wall_run'}):
            raise ValueError(sid)
        totals['groups'] += full
        totals['joint'] += full and all(not r['misses'] for r in row.values())
        for s, r in row.items():
            if s in BASIC:
                old = round(walls[sid][0][0],8) if s=='wall_run' else timing[sid][s]['score']
                if old != r['score']:
                    raise ValueError((sid,s))
            if r['misses']:
                totals['ten_misses'] += full
                totals.update(r['misses'].keys())
                print(sid, s, r['misses'])
    print(totals)
    return totals


if __name__ == '__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])), indent=1, allow_nan=False))
    else:
        report(json.loads((HERE/'scores.json').read_bytes()))
