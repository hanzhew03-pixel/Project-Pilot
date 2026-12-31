"""Offline diagnostics on verified development slices only. No gate mutation."""
from itertools import combinations
from pathlib import Path
from statistics import median
from unittest.mock import patch
import argparse
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tools/headless_arena"))
import live_gate_runner11 as runner


def stop_interval(trace):
    """Return the open-left, closed-right bracket of first rest."""
    if not trace or not all(math.isfinite(s.t) and math.isfinite(math.hypot(*s.vel[:2]))
                            for s in trace):
        raise ValueError("invalid data")
    if any(b.t <= a.t for a, b in zip(trace, trace[1:])):
        raise ValueError("unordered time")
    if math.hypot(*trace[0].vel[:2]) <= 1e-3:
        raise ValueError("already at rest")
    for a, b in zip(trace, trace[1:]):
        if not a.grounded or not b.grounded:
            raise ValueError("lost floor")
        if math.hypot(*b.vel[:2]) <= 1e-3:
            return (a.t, b.t)
    raise ValueError("stop missing")


def separation(a, b):
    # Zero separation is not proof that the two underlying stop times agree.
    return max(0., a[0]-b[1], b[0]-a[1])


def flight(trace, event):
    if event not in ('kick', 'double'):
        raise ValueError("unknown event")
    indices = [i for i, s in enumerate(trace) if event in s.events]
    if len(indices) != 1 or not indices[0]:
        raise ValueError("ambiguous impulse")
    i = indices[0]
    j = next((k for k in range(i+1, len(trace)) if trace[k].grounded), None)
    if j is None or j-i < 4:
        raise ValueError("insufficient flight")
    window = trace[i:j]
    if any(s.grounded or s.wall_normal is not None for s in window):
        raise ValueError("interrupted flight")
    if any(set(s.events).intersection(('jump','double','kick','wall','impact'))
           for s in window[1:]):
        raise ValueError("extra event")
    if any(not (math.isfinite(s.vel[2]) and math.isfinite(s.t)) for s in trace[i-1:j+1]):
        raise ValueError("invalid flight")
    if any(b.t <= a.t for a,b in zip(trace[i-1:j], trace[i:j+1])):
        raise ValueError("unordered time")
    slopes = [(a.vel[2]-b.vel[2])/(b.t-a.t) for a,b in combinations(window, 2)]
    if min(slopes) <= 0:
        raise ValueError("non-ballistic velocity")
    dt = trace[i].t-trace[i-1].t
    dv = trace[i].vel[2] - (trace[i-1].vel[2] if event=='double' else 0.)
    return dict(samples=len(window), local_g=slopes[0], median_g=median(slopes),
                local=dv+slopes[0]*dt, alternative=dv+median(slopes)*dt)


def audit(arena, skill, trial):
    raw = []
    touches = []
    original = runner._run_60hz_causal_arena

    def observe(*args, **kwargs):
        if skill == 'freefall':
            kwargs['floor_touches'] = touches
        samples = original(*args, **kwargs)
        raw.extend(samples)
        return samples

    with patch.object(runner, '_run_60hz_causal_arena', observe):
        real, sim = runner.slice_and_replay_maneuver(
            arena, skill, trial['frames'], trial['events'])
    extract = runner.gx.EXTRACTORS[skill]
    x, y = extract(real), extract(sim)
    pair = runner.gx.pair_with_direction_check(x,y)
    result = dict(score=pair['score'], direction=pair['direction_ok'], match=pair['event_match'])
    try:
        if skill in ('freefall', 'wall_run'):
            result.update(real_record=x.record, sim_record=y.record)
            if skill == 'freefall':
                end = next(i for i,s in enumerate(real) if s.grounded and s.wall_normal is None)
                result['landing_interval'] = [real[end-1].t,real[end].t]
                contact = next((s for s in touches if s.t <= real[-1].t), None)
                if contact is not None:
                    result['sim_sweep_time'] = contact.t
        elif skill=='brake':
            a = stop_interval(real)
            b = stop_interval([s for s in raw if s.t <= real[-1].t + 1e-6])
            result.update(observed=a, native=b, gap=separation(a,b),
                          distance_error=y.record['stop_distance']-x.record['stop_distance'])
        elif skill in ('wall_kick','double_jump'):
            event, key = ('kick','upward_speed') if skill=='wall_kick' else ('double','second_impulse')
            a, b = flight(real,event), flight(sim,event)
            if any(not math.isclose(v['local'], r.record[key], abs_tol=1e-6)
                   for v,r in ((a,x),(b,y))):
                raise ValueError("baseline mismatch")
            result.update(real=a, sim=b)
    except ValueError as exc:
        result['diagnostic_excluded'] = str(exc)
    return result


def run(base, series):
    arena = runner.Arena(runner.Geometry(runner.DEFAULT_ANGEL_CITY_ROOT), runner.DEFAULT_CANDIDATE_CONFIG)
    records = {}
    for i in range(1, 7 if series == 19 else 5):
        prefix = f'dev{series}b{i}'
        jobs = runner.build_frozen_motion_90_plan('dryrun', seed=series*1000+i, prefix=prefix)['plans'][:3]
        for job in jobs:
            sid = job['session']
            path = base/prefix/(sid+'.log')
            trials = runner.parse_m90_log(path.read_text(encoding='utf8').splitlines())
            if len(trials) != len(job['order']):
                raise ValueError("wrong trial count")
            row = records[sid] = {}
            for skill in runner.gx.EXTRACTORS:
                slot = 'sprint_brake' if skill in ('sprint','brake') else skill
                tid = sid+'_t'+str(job['order'].index(slot))
                tr = trials[prefix+'_m',tid]
                if tr['skill'] != slot or tr['t_start'] is None or tr['t_end'] is None:
                    raise ValueError("wrong slot or missing boundary")
                try:
                    row[skill] = audit(arena, skill, tr)
                except ValueError:
                    row[skill] = dict(unverified=True)
    return records


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('root', type=Path)
    ap.add_argument('series', type=int, choices=(19,20))
    args = ap.parse_args()
    print(json.dumps(run(args.root, args.series), allow_nan=False, indent=1))
