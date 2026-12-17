"""Score a frozen speed model on a separate v1 recording without refitting."""
import json
import math
import sys
from pathlib import Path
from tools.train_speed import examples, speed_rows


def score(model, lines):
    if (not isinstance(model, dict) or type(model.get("version")) is not int
            or model["version"] != 1
            or model.get("target") != "horizontal_speed_delta_250ms"):
        raise ValueError("wrong_model")
    scale, weights = model.get("scale"), model.get("weights")
    for vector in (scale, weights):
        if (not isinstance(vector, list) or len(vector) != 3
                or not all(type(v) in (int, float) and math.isfinite(v)
                           for v in vector)):
            raise ValueError("bad_vector")
    if min(scale) < 1:
        raise ValueError("bad_scale")
    rows = speed_rows(lines)
    pairs = examples(rows)
    if len(pairs) < 20 or not any(abs(y) >= 1 for _, y in pairs):
        raise ValueError("insufficient_motion")
    errors = []
    for features, actual in pairs:
        prediction = sum(x/s*w for x,s,w in zip(features, scale, weights))
        errors.append(prediction-actual)
    rmse = math.sqrt(sum(e*e for e in errors)/len(errors))
    baseline = math.sqrt(sum(y*y for _,y in pairs)/len(pairs))
    result = dict(samples=len(rows), pairs=len(pairs), rmse=rmse,
                  baseline_rmse=baseline, gain_pct=100*(1-rmse/baseline))
    if not all(math.isfinite(v) for v in result.values()):
        raise ValueError("nonfinite")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python -m tools.score_speed MODEL.json OTHER_SESSION.jsonl")
    try:
        model = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
        with Path(sys.argv[2]).open(encoding="utf-8-sig") as stream:
            print(json.dumps(score(model, stream), allow_nan=False))
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        sys.exit("score stopped: " + (str(exc) if type(exc) is ValueError
                                      else type(exc).__name__))
