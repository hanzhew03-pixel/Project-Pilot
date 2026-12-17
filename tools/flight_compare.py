"""归档腾空片段的固定假设对照。只打印汇总，不拟合参数。"""
from collections import deque
from math import hypot, isfinite
from statistics import fmean, median
import json
import sys

from tools.check_observations import iter_validated, validated_span
from tools.pilot_sim import GRAVITY, RUN_SPEED, free_flight
from tools.sim_probe import flight_exclusion

GRAVITIES = {"constant": 0, "script": 750, "sim": GRAVITY}


def _mean(values):
    return fmean(values) if values else None


def _errors(a, b):
    """只用起点状态预测，终点参与评分，按实际游戏时间计。"""
    dt = validated_span(a, b)
    x0, y0, z0 = a["position"]
    x1, y1, z1 = b["position"]
    u, v, w = a["velocity"]
    p, q, r = b["velocity"]
    start = hypot(u, v)
    finish = hypot(p, q)
    out = {
        "dt": dt,
        "entry": start,
        "end": finish,
        "xy": hypot(x0 + u * dt - x1, y0 + v * dt - y1),
        "vxy": hypot(p - u, q - v),
        "speed": abs(finish - start),
    }
    for name, gravity in GRAVITIES.items():
        z, vz = free_flight(z0, w, dt, gravity=gravity)
        out[name + "_z"] = abs(z - z1)
        out[name + "_vz"] = vz - r
    if not all(map(isfinite, out.values())):
        raise ValueError("数值溢出")
    return out


def _summary(errors, segments):
    high = [e for e in errors if e["entry"] >= RUN_SPEED]
    durations = [e["dt"] for e in errors]
    vertical = {}
    for name in GRAVITIES:
        vz = [e[name + "_vz"] for e in errors]
        absolute = list(map(abs, vz))
        vertical[name] = {
            "z_mae": _mean([e[name + "_z"] for e in errors]),
            "vz_mae": _mean(absolute),
            "vz_median_abs": median(absolute) if absolute else None,
            "vz_bias": _mean(vz),
        }
    return {
        "windows": len(errors),
        "segments": segments,
        "duration_s": [min(durations), max(durations)] if durations else None,
        "vertical": vertical,
        "horizontal_mae": {k: _mean([e[k] for e in errors]) for k in ("xy", "vxy", "speed")},
        "high_entry": {
            "windows": len(high),
            "end_still_high": sum(e["end"] >= RUN_SPEED for e in high),
            "mean_end_over_entry": _mean([e["end"] / e["entry"] for e in high]),
        },
    }


def compare_flights(lines):
    """连续三对都通过 041 筛选才评分，允许重叠，另计连续段数。"""
    recent = deque(maxlen=4)
    one, matched_one, three = [], [], []
    short_runs = long_runs = pairs = 0
    for row in iter_validated(lines):
        if recent:
            pairs += 1
            if flight_exclusion(recent[-1], row) is not None:
                recent.clear()
            else:
                if len(recent) == 1:
                    short_runs += 1
                if len(recent) == 3:
                    long_runs += 1
                one.append(_errors(recent[-1], row))
        recent.append(row)
        if len(recent) == 4:
            # 用同一起点的一步误差作对照，避免把样本组成差异当成误差累积。
            matched_one.append(one[-3])
            three.append(_errors(recent[0], recent[-1]))
    if not pairs:
        raise ValueError("至少需要两条样本")
    return {
        "pairs": pairs,
        "gravity": GRAVITIES.copy(),
        "one": _summary(one, short_runs),
        "matched_one": _summary(matched_one, long_runs),
        "three": _summary(three, long_runs),
    }


def main():
    if len(sys.argv) != 2:
        return 2
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as stream:
            result = compare_flights(stream)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (OSError, ValueError, ArithmeticError) as exc:
        print("归档对照失败", type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
