"""Offline horizontal-speed diagnostics on one validated v1 stream."""
import json
import math
import sys
from pathlib import Path
from statistics import median
from tools.check_observations import iter_validated

REF = 260.0
GAP = 0.125


def summarize(lines):
    rows = list(iter_validated(lines))
    if len(rows) < 2:
        raise ValueError("short_stream")
    series = [(r["time_s"], math.hypot(*r["velocity"][:2])) for r in rows]
    groups = {k: [] for k in ("wall_enter", "wall_exit", "jump_event", "landing")}
    area = duration = fast = 0.
    for i in range(1, len(rows)):
        a, b = rows[i-1], rows[i]
        t0, u = series[i-1]
        t, v = series[i]
        dt = t-t0
        if dt <= GAP:
            duration += dt
            area += dt*(u+v)/2
            if min(u,v) >= REF:
                fast += dt
            elif max(u,v) > REF:
                fast += dt*(max(u,v)-REF)/abs(u-v)
        if a["wall_running"] is False and b["wall_running"] is True:
            groups["wall_enter"].append(i)
        if a["wall_running"] is True and b["wall_running"] is False:
            groups["wall_exit"].append(i)
        if b["jump_pressed"] is True:
            groups["jump_event"].append(i)
        if a["grounded"] is False and b["grounded"] is True:
            groups["landing"].append(i)
    if not duration:
        raise ValueError("no_continuous_samples")

    def events(indices):
        retained, recovery = [], []
        slow = gaps = losses = 0
        for i in indices:
            start, entry = series[i-1]
            if entry < 0.8*REF:
                slow += 1
                continue
            t = series[i][0]
            window = []
            prev = start
            for j in range(i, len(series)):
                now, speed = series[j]
                if now-prev > GAP:
                    break
                prev = now
                window.append((now-t, speed/entry))
                if now-t >= 1-1e-8:
                    break
            if not window or window[-1][0] < 1-1e-8:
                gaps += 1
                continue
            lowest = min(r for dt,r in window if dt <= .5+1e-8)
            retained.append(lowest)
            if lowest < .95:
                losses += 1
                first = next(k for k,(_,r) in enumerate(window) if r < .95)
                for elapsed, ratio in window[first+1:]:
                    if elapsed > 1+1e-8:
                        break
                    if ratio >= .95:
                        recovery.append(elapsed-window[first][0])
                        break
        return dict(candidates=len(indices), low_entry=slow, incomplete=gaps,
                    valid=len(retained), losses=losses, recovered=len(recovery),
                    median_min_pct=100*median(retained) if retained else None,
                    median_recovery_s=median(recovery) if recovery else None)

    return dict(seconds=duration, skipped_s=max(0.,series[-1][0]-series[0][0]-duration),
                mean_speed=area/duration, fast_pct=100*fast/duration,
                events={k:events(v) for k,v in groups.items()})


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m tools.speed_retention SESSION.jsonl")
    with Path(sys.argv[1]).open(encoding="utf-8-sig") as stream:
        print(json.dumps(summarize(stream), allow_nan=False))
