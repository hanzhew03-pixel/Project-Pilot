"""Offline 300 ms horizontal speed trend experiment, one session per split."""
import json
import math
import sys
from pathlib import Path
from tools.check_observations import iter_validated

REF = 260.


def speed(r):
    return math.hypot(*r["velocity"][:2])


def features(prev, r):
    v = speed(r)
    delta = (v-speed(prev))/(r["time_s"]-prev["time_s"])
    x = [1., v/REF, math.tanh(delta/1000), float(v >= REF)]
    for key in ("grounded", "wall_running", "jump_pressed", "forward", "right"):
        z = r[key]
        x.extend([float(z or 0), float(z is None)])
    x.extend([float(prev["grounded"] is False and r["grounded"] is True),
              math.tanh(r["velocity"][2]/REF)])
    return x


def samples(rows):
    for i in range(1,len(rows)-1):
        prev, r = rows[i-1:i+1]
        if r["time_s"]-prev["time_s"] > .125:
            continue
        target = r["time_s"]+.3
        left = r
        for j in range(i+1,len(rows)):
            right = rows[j]
            dt = right["time_s"]-left["time_s"]
            if dt > .125:
                break
            if right["time_s"] >= target-1e-8:
                f = min(1., (target-left["time_s"])/dt)
                v = speed(r)
                change = speed(left)*(1-f)+speed(right)*f-v
                band = .05*max(REF,v)
                label = 0 if change < -band else 2 if change > band else 1
                yield features(prev,r), label
                break
            left = right


def logits(w,x):
    return [sum(a*b for a,b in zip(row,x)) for row in w]


def fit(data, width, *, balanced=False):
    weights = [1.] * 3
    if balanced:
        counts = [sum(y == k for _, y in data) for k in range(3)]
        if not all(counts):
            raise ValueError("missing_training_class")
        weights = [len(data)/(3*n) for n in counts]
    w = [[0.]*width for _ in range(3)]
    for _ in range(40):
        grad = [[0.]*width for _ in w]
        for x,y in data:
            z = logits(w,x)
            ex = [math.exp(q-max(z)) for q in z]
            for k in range(3):
                err = weights[y]*(ex[k]/sum(ex)-(k==y))
                for j in range(width):
                    grad[k][j] += err*x[j]
        for k in range(3):
            for j in range(width):
                w[k][j] -= .2*grad[k][j]/len(data)
    return w


def assess(data,w):
    matrix = [[0]*3 for _ in range(3)]
    for x,y in data:
        z = logits(w,x)
        if not all(map(math.isfinite,z)):
            raise ValueError("nonfinite")
        matrix[y][max(range(3),key=z.__getitem__)] += 1
    recalls = [row[k]/sum(row) if sum(row) else None for k,row in enumerate(matrix)]
    totals = [sum(col) for col in zip(*matrix)]
    precision = [matrix[k][k]/n if n else None for k,n in enumerate(totals)]
    return dict(matrix=matrix, recall=recalls, precision=precision,
                balanced_accuracy=None if None in recalls else sum(recalls)/3)


def compare(train,test):
    if not train or not test or train[0]["session"] == test[0]["session"]:
        raise ValueError("require_separate_sessions")
    a,b = list(samples(train)),list(samples(test))
    if min(len(a),len(b)) < 20 or len({y for _,y in a}) != 3:
        raise ValueError("insufficient_coverage")
    models = {"constant_hold":[[0.],[1.],[0.]], "speed_only":fit(a,4),
              "context":fit(a,len(a[0][0])),
              "balanced_speed":fit(a,4,balanced=True),
              "balanced_context":fit(a,len(a[0][0]),balanced=True)}
    return dict(train_pairs=len(a),test_pairs=len(b),
                training_scores={name:assess(a,w) for name,w in models.items()},
                scores={name:assess(b,w) for name,w in models.items()})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python -m tools.speed_trend TRAIN.jsonl TEST.jsonl")
    def read(path):
        with Path(path).open(encoding="utf-8-sig") as stream:
            return list(iter_validated(stream))
    print(json.dumps(compare(read(sys.argv[1]),read(sys.argv[2])),allow_nan=False))
