"""Read-only first-ground provenance on the round 36 development set."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
from collections import Counter

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / 'calibration36'
sys.path.insert(0, str(PREV))
from audit import l, sample


def ledger(name):
    return json.loads((PREV / name).read_bytes())


def observe(arena, trial, expected):
    original = arena.step
    hz = arena.cfg['hz']
    steps = []

    def record(*args, **kwargs):
        before = l.gx._arena_grounded(arena)
        original(*args, **kwargs)
        hit = arena.floor_touch
        after = l.gx._arena_grounded(arena)
        steps.append((before, after, None if hit is None else hit['time'],
                      float(arena.vel[2]), float(arena.feet[2])))

    with patch.object(arena, 'step', record):
        actual = sample(arena, trial, 'freefall')
    if actual != expected:
        raise ValueError('round 36 mismatch')
    return classify(steps, hz)


def classify(steps, hz):
    if not steps or steps[0][0]:
        raise ValueError('no airborne start')
    for i, (before, after, hit, vz, z) in enumerate(steps):
        if before or (hit is not None and not 0 <= hit <= 1/hz):
            raise ValueError('inconsistent step')
        if hit is not None:
            return dict(source='sweep', step=i+1, ms=round((i/hz+hit)*1000, 4),
                        grounded=after)
        if after:
            if i+1 == len(steps) or not steps[i+1][0]:
                raise ValueError('unconfirmed probe')
            return dict(source='probe', step=i+1, ms=round((i+1)*1000/hz, 4),
                        vz=round(vz, 5), next_vz=round(steps[i+1][3], 5),
                        next_dz=round(steps[i+1][4]-z, 6),
                        later_hit=any(s[2] is not None for s in steps[i+1:]))
    raise ValueError('no contact')


def run(root):
    arena = l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT), l.DEFAULT_CANDIDATE_CONFIG)
    out = {}
    for sid, row in ledger('timing.json').items():
        if row['freefall'].get('unverified'):
            continue
        path = root / sid.split('_')[0] / (sid + '.log')
        trials = l.parse_m90_log(path.read_text(encoding='utf8').splitlines())
        tr, = [t for t in trials.values() if t['skill'] == 'freefall']
        out[sid] = observe(arena, tr, row['freefall'])
    return out


def summary(data):
    timing, walls = ledger('timing.json'), ledger('wall.json')
    if set(timing) != set(walls) or set(data) != set(timing)-{'dev21b2_s03'}:
        raise ValueError('incomplete development set')
    print(Counter(r['source'] for r in data.values()))
    for sid, r in data.items():
        f = timing[sid]['freefall']
        if r['source'] == 'probe':
            print(sid, r, f['bracket_ms'])
        elif r['ms'] != f['sim_ms']:
            raise ValueError(sid)
    failures = Counter()
    for sid, row in timing.items():
        if 'sprint' in row:
            failed = [k for k in ('sprint','brake','freefall') if not row[k]['passed']]
            if walls[sid][0][0] < l.motion_gate.MINIMUM:
                failed.append('wall_run')
            failures[tuple(failed)] += 1
    print(failures)
    return failures


if __name__ == '__main__':
    if len(sys.argv) == 2:
        print(json.dumps(run(Path(sys.argv[1])), indent=1, allow_nan=False))
    else:
        summary(json.loads((HERE / 'contacts.json').read_bytes()))
