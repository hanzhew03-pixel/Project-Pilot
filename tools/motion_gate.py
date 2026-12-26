"""D-054: fail closed on missing or unreviewed evidence. Never runs training."""
from math import isfinite
from fractions import Fraction
from decimal import Decimal, InvalidOperation
import json
import re
import sys

from tools.physics_confidence import lower95

VERSION = "motion-90-v1"
TRIALS = 46
MINIMUM = Fraction(9, 10)
# Keys are observables, not simulator configuration. All values are magnitudes
# in engine units or seconds. Relative error uses the reference, not the model.
REQUIRED = {
    "sprint": ("speed", "accel_time", "distance"),
    "brake": ("stop_time", "stop_distance"),
    "freefall": ("gravity", "duration", "impact_speed"),
    "jump": ("launch_speed", "apex", "duration"),
    "double_jump": ("second_impulse", "apex", "duration"),
    "air_turn": ("turn_degrees", "lateral_distance", "exit_speed"),
    "slide": ("entry_speed", "distance", "duration"),
    "wall_run": ("distance", "duration", "height_change"),
    "wall_kick": ("outward_speed", "upward_speed", "range"),
    "collision": ("contact_time", "travel", "tangential_speed"),
}
LABELS = {"ground", "air", "wall", "ceiling", "slide", "kick", "double", "fall",
          "impact", "stop", "jump", "turn", "run"}
REQUIRED_EVENT = dict(zip(REQUIRED, ("run", "stop", "fall", "jump", "double",
                                      "turn", "slide", "wall", "kick", "impact")))
MAX_BYTES = 2_097_152


def _require(ok):
    if not ok:
        raise ValueError("invalid or incomplete motion evidence")


def _number(x):
    if type(x) is Decimal:
        return (x.is_finite() and len(x.as_tuple().digits) <= 32
                and abs(x.as_tuple().exponent) <= 64 and 0 <= x <= 1000000)
    return type(x) in (int, float) and 0 <= x <= 1e6 and isfinite(x)


def _exact_score(skill, real, sim):
    """Return worst matched-scalar similarity and exact event agreement."""
    _require(type(skill) is str and skill in REQUIRED)
    for record in (real, sim):
        _require(type(record) is dict and set(record) == {*REQUIRED[skill], "events"})
        events = record["events"]
        _require(type(events) is list and 0 < len(events) <= 64)
        _require(all(type(v) is str and v in LABELS for v in events))
        _require(all(_number(record[k]) for k in REQUIRED[skill]))
    _require(REQUIRED_EVENT[skill] in real["events"])
    scores = []
    for k in REQUIRED[skill]:
        v, estimate = Fraction(str(real[k])), Fraction(str(sim[k]))
        # Stationary inputs cannot establish a positive movement capability.
        _require(v > 0 or k in ("height_change", "tangential_speed"))
        if v == 0:
            scores.append(Fraction(int(estimate == 0)))
        else:
            scores.append(max(Fraction(0), 1 - abs(estimate-v)/v))
    return min(scores), real["events"] == sim["events"]


def trial_score(skill, real, sim):
    score, match = _exact_score(skill, real, sim)
    return float(score), match


def _identifier(name):
    return type(name) is str and re.fullmatch(r"[a-z0-9_-]{1,64}", name) is not None


def evaluate(manifest, rows):
    """One row per independent session, with all maneuvers in that session.

    Metadata cannot prove provenance. The operator verifies IDs, sources,
    alignment, lack of tuning leakage and the simulator revision separately.
    """
    _require(type(manifest) is dict and set(manifest) == {
        "protocol", "revision", "sessions", "excluded", "frozen", "reviewed"})
    _require(manifest["protocol"] == VERSION and _identifier(manifest["revision"]))
    for tag in ("sessions", "excluded"):
        items = manifest[tag]
        _require(type(items) is list and all(map(_identifier, items)))
        _require(len(items) == len(set(items)))
    _require(len(manifest["sessions"]) == TRIALS)
    _require(not set(manifest["sessions"]).intersection(manifest["excluded"]))
    _require(manifest["frozen"] is True and manifest["reviewed"] is True)
    _require(type(rows) is list and len(rows) <= TRIALS)
    ids, sources = set(), set()
    wins = dict.fromkeys(REQUIRED, 0)
    similarity = dict.fromkeys(REQUIRED, Fraction(0))
    passed = mismatches = 0
    for row in rows:
        _require(type(row) is dict and set(row) == {
            "session", "source_id", "origin", "independent", "revision", "pairs"})
        sid, source = row["session"], row["source_id"]
        _require(_identifier(sid) and sid in manifest["sessions"] and sid not in ids)
        _require(_identifier(source) and source not in sources and source not in manifest["excluded"])
        _require(row["origin"] == "heldout_real" and row["independent"] is True)
        _require(row["revision"] == manifest["revision"])
        ids.add(sid)
        sources.add(source)
        pairs = row["pairs"]
        _require(type(pairs) is dict and pairs.keys() == REQUIRED.keys())
        session_pass = True
        for skill, pair in pairs.items():
            _require(type(pair) is dict and set(pair) == {"real", "sim"})
            score, match = _exact_score(skill, pair["real"], pair["sim"])
            ok = match and score >= MINIMUM
            wins[skill] += int(ok)
            mismatches += int(not match)
            similarity[skill] += score if match else 0
            session_pass &= ok
        passed += int(session_pass)
    n = len(rows)
    bound = lower95(passed, n) if n else 0.
    averages = {k: v/n if n else None for k,v in similarity.items()}
    qualifies = (n == TRIALS and not mismatches and bound >= MINIMUM
                 and all(v >= MINIMUM for v in averages.values()))
    return {"protocol": VERSION, "status": "eligible_for_review" if qualifies else "blocked",
            "observed": n, "required": TRIALS, "joint_passes": passed,
            "joint_lower95": bound, "event_mismatches": mismatches, "passes": wins,
            "mean_similarity": {k: float(v) if v is not None else None
                                for k,v in averages.items()},
            "below_mean_minimum": [k for k,v in averages.items()
                                   if v is not None and v < MINIMUM]}


def _unique(pairs):
    data = dict(pairs)
    _require(len(data) == len(pairs))
    return data


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES+1)
        _require(len(raw) <= MAX_BYTES)
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_float=Decimal)
        _require(type(data) is dict and set(data) == {"manifest", "rows"})
        result = evaluate(**data)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, InvalidOperation):
        print('{"status":"blocked","reason":"invalid_or_missing_evidence"}')
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "eligible_for_review" else 1


if __name__ == "__main__":
    raise SystemExit(main())
