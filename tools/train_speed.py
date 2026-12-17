"""CPU smoke training on one v1 session. Predict horizontal speed 250 ms ahead."""
import json
import math
from pathlib import Path
import sys
from tools.check_observations import iter_validated, validated_span


def examples(rows):
    pairs = []
    j = 0
    for i in range(1, len(rows)):
        t, speed = rows[i]
        prev_t, prev_speed = rows[i-1]
        j = max(i+1, j)
        while j < len(rows) and rows[j][0] - t < 0.25 - 1e-8:
            j += 1
        if j == len(rows):
            break
        if rows[j][0]-t > 0.32 or any(
                rows[k][0]-rows[k-1][0] > 0.125 for k in range(i, j+1)):
            continue
        pairs.append(((1., speed, (speed-prev_speed)/(t-prev_t)),
                      rows[j][1]-speed))
    return pairs


def speed_rows(lines):
    rows = []
    for row in iter_validated(lines):
        if len(rows) >= 20000:
            raise ValueError("sample_limit")
        if not rows:
            first = row
        speed = math.hypot(*row["velocity"][:2])
        if not math.isfinite(speed):
            raise ValueError("nonfinite")
        rows.append((validated_span(first, row) if rows else 0., speed))
    return rows


def train(lines, emit):
    rows = speed_rows(lines)
    cut = len(rows)*4//5
    fit, hold = examples(rows[:cut]), examples(rows[cut:])
    if len(fit) < 80 or len(hold) < 20:
        raise ValueError("need_more_samples")
    if any(max(abs(y) for _, y in part) < 1 for part in (fit, hold)):
        raise ValueError("need_speed_changes_in_both_parts")
    scale = [max(1., max(abs(x[k]) for x,_ in fit)) for k in range(3)]
    if not all(map(math.isfinite, scale)):
        raise ValueError("nonfinite")
    def normalize(part):
        return [(tuple(a/b for a,b in zip(x,scale)), y) for x,y in part]
    fit, hold = normalize(fit), normalize(hold)
    w = [0.,0.,0.]
    def residual(x,y):
        return sum(a*b for a,b in zip(w,x))-y
    def rmse(part):
        return math.sqrt(sum(residual(x,y)**2 for x,y in part)/len(part))
    baseline = rmse(hold)
    for epoch in range(1, 11):
        grad = [0.,0.,0.]
        for x,y in fit:
            err = residual(x,y)
            for k in range(3):
                grad[k] += err*x[k]
        w = [a-0.2*b/len(fit) for a,b in zip(w,grad)]
        metrics = dict(epoch=epoch, train_rmse=rmse(fit), val_rmse=rmse(hold),
                       baseline_rmse=baseline, samples=len(rows),
                       train_pairs=len(fit), val_pairs=len(hold))
        if not all(map(math.isfinite, metrics.values())):
            raise ValueError("nonfinite")
        emit(metrics)
    return dict(version=1, target="horizontal_speed_delta_250ms",
                scale=scale, weights=w, final=metrics)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python -m tools.train_speed INPUT.jsonl NEW_MODEL.json")
    try:
        with Path(sys.argv[1]).open(encoding="utf-8-sig") as stream:
            model = train(stream, lambda m: print(json.dumps(m), flush=True))
        with Path(sys.argv[2]).open("x", encoding="utf-8") as out:
            json.dump(model, out, allow_nan=False)
    except (OSError, ValueError, ArithmeticError) as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        sys.exit("training stopped: " + reason)
