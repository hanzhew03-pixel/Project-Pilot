"""Speed-stratified diagnostics for the weighted trend models (offline only)."""
import json
import math
import sys
from pathlib import Path
from tools.check_observations import iter_validated
from tools.speed_trend import REF, fit, logits, samples

GROUPS = ("static_le1", "low_1_208", "transition_208_260", "high_ge260")


def speed_group(feature):
    """Bucket a window using current speed from feature x[1] * REF.

    Snap values within 1e-9 of an exact boundary to that boundary so a
    round-trip through feature scaling cannot misclassify 1/208/260.
    """
    v = feature[1] * REF
    for boundary in (1.0, 208.0, 260.0):
        if abs(v - boundary) < 1e-9:
            v = boundary
            break
    if v <= 1.0:
        return "static_le1"
    if v < 208.0:
        return "low_1_208"
    if v < 260.0:
        return "transition_208_260"
    return "high_ge260"


def _ratio(n, d):
    return n / d if d else None


def analyze(train, test):
    if not train or not test or train[0]["session"] == test[0]["session"]:
        raise ValueError("require_separate_sessions")
    a, b = list(samples(train)), list(samples(test))
    if min(len(a), len(b)) < 20 or len({y for _, y in a}) != 3:
        raise ValueError("insufficient_coverage")
    widths = {"balanced_speed": 4, "balanced_context": len(a[0][0])}
    out = {"train_pairs": len(a), "test_pairs": len(b), "models": {}}
    for name, width in widths.items():
        w = fit(a, width, balanced=True)
        total = [[0] * 3 for _ in range(3)]
        groups = {
            g: {"matrix": [[0] * 3 for _ in range(3)], "support": [0, 0, 0]}
            for g in GROUPS
        }
        for x, y in b:
            z = logits(w, x)
            if not all(map(math.isfinite, z)):
                raise ValueError("nonfinite")
            pred = max(range(3), key=z.__getitem__)
            total[y][pred] += 1
            bucket = speed_group(x)
            groups[bucket]["matrix"][y][pred] += 1
            groups[bucket]["support"][y] += 1
        summed = [
            [
                sum(groups[g]["matrix"][r][c] for g in GROUPS)
                for c in range(3)
            ]
            for r in range(3)
        ]
        if summed != total:
            raise ValueError("group_sum_mismatch")
        groups_out = {}
        for g in GROUPS:
            matrix = groups[g]["matrix"]
            support = groups[g]["support"]
            row_sums = [sum(row) for row in matrix]
            if row_sums != support:
                raise ValueError("support_mismatch")
            predicted_counts = [sum(matrix[r][c] for r in range(3)) for c in range(3)]
            recalls = [_ratio(matrix[k][k], row_sums[k]) for k in range(3)]
            precisions = [_ratio(matrix[k][k], predicted_counts[k]) for k in range(3)]
            groups_out[g] = {
                "support": support,
                "matrix": matrix,
                "predicted_counts": predicted_counts,
                "recall": recalls,
                "precision": precisions,
                "hold_predicted_up_rate": _ratio(matrix[1][2], row_sums[1]),
            }
        total_up_fp = total[0][2] + total[1][2]
        by_group = {}
        for g in GROUPS:
            td = groups[g]["matrix"][0][2]
            th = groups[g]["matrix"][1][2]
            n = td + th
            by_group[g] = {
                "true_decrease_to_up": td,
                "true_hold_to_up": th,
                "total": n,
                "share_of_all_up_fp": _ratio(n, total_up_fp),
            }
        out["models"][name] = {
            "total_matrix": total,
            "sum_matches_total": summed == total,
            "groups": groups_out,
            "up_false_positives": {
                "total": total_up_fp,
                "by_true_class": {
                    "decrease": {
                        "count": total[0][2],
                        "share": _ratio(total[0][2], total_up_fp),
                    },
                    "hold": {
                        "count": total[1][2],
                        "share": _ratio(total[1][2], total_up_fp),
                    },
                },
                "by_group": by_group,
            },
        }
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python -m tools.speed_trend_by_speed TRAIN.jsonl TEST.jsonl")
    def read(path):
        with Path(path).open(encoding="utf-8-sig") as stream:
            return list(iter_validated(stream))
    try:
        print(json.dumps(analyze(read(sys.argv[1]), read(sys.argv[2])), allow_nan=False))
    except (OSError, ValueError, ArithmeticError) as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        sys.exit("analysis stopped: " + reason)
