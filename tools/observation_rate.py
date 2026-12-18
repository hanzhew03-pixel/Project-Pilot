"""Offline observation-rate evaluation for synthetic/provided records.

This module does not access the game or claim any engine/API data source.
Records must carry source, nonnegative integer seq, finite time_s, position,
velocity and bool grounded. Supply one segment per call. Optional session,
run_id and map must be consistent throughout. The calculated rate is for
record timestamps only; this cannot establish freshness or authority of
the underlying game state. Duplicates are repeated (source, seq) reads, never
payload equality (stationary states can be identical). Rollbacks are older seq
or decreasing time_s. Frequency uses accepted source observations and positive
inter-source intervals: positive_intervals / (last_time_s - first_time_s).
"""
import json
import math
import statistics
import sys
from pathlib import Path

if __package__:
    from .check_observations import unique
else:  # Direct invocation via python tools/observation_rate.py
    from check_observations import unique


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _vec3(value):
    return (isinstance(value, (list, tuple)) and len(value) == 3
            and all(_finite(x) for x in value))


def _validate(record):
    if not isinstance(record, dict):
        raise ValueError("invalid record")
    if not {"source", "seq", "time_s", "position", "velocity", "grounded"} <= set(record):
        raise ValueError("missing field")
    source = record["source"]
    seq = record["seq"]
    time_s = record["time_s"]
    if not isinstance(source, str) or not source.strip():
        raise ValueError("invalid source")
    if type(seq) is not int or seq < 0:
        raise ValueError("invalid seq")
    if not _finite(time_s) or time_s < 0 or float(time_s) != time_s:
        raise ValueError("invalid time")
    if not _vec3(record["position"]) or not _vec3(record["velocity"]):
        raise ValueError("invalid state")
    if type(record["grounded"]) is not bool:
        raise ValueError("invalid grounded")
    for field in ("session", "run_id", "map"):
        if field in record and (not isinstance(record[field], str) or not record[field].strip()):
            raise ValueError("invalid segment identifier")
    segment = (source, record.get("session"), record.get("run_id"), record.get("map"))
    return segment, seq, float(time_s)


def _p95(values):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[index]


def summarize(records):
    """Return aggregate source-observation rate statistics; no raw payload."""
    seen = {}
    segment = None
    last_seq = None
    last_time = None
    first_time = None
    intervals = []
    accepted = duplicates = rollbacks = zero = 0
    for record in records:
        identity, seq, time_s = _validate(record)
        if segment is None:
            segment = identity
        elif identity != segment:
            raise ValueError("mixed sources or segments")
        # Ignore delivery metadata. Only identical source measurements can
        # be replayed; a restarted sequence must be analyzed separately.
        sample = (time_s, tuple(record["position"]), tuple(record["velocity"]), record["grounded"])
        if seq in seen:
            if seen[seq] != sample:
                raise ValueError("conflicting observation for sequence")
            duplicates += 1
            continue
        seen[seq] = sample
        if last_seq is not None and seq <= last_seq:
            rollbacks += 1
            continue
        if last_time is not None and time_s < last_time:
            rollbacks += 1
            continue
        accepted += 1
        if last_time is None:
            first_time = time_s
        else:
            dt = time_s - last_time
            if dt > 0:
                intervals.append(dt)
            else:
                zero += 1
        last_seq = seq
        last_time = time_s
    span = None if first_time is None else last_time - first_time
    frequency = None
    if span is not None and span > 0 and intervals:
        frequency = len(intervals) / span
    ms = [value * 1000.0 for value in intervals]
    median = statistics.median(ms) if ms else None
    if ms and not all(map(math.isfinite, (frequency, median, max(ms)))):
        raise ValueError("unrepresentable rate or interval")
    source = segment[0] if segment else None
    return dict(
        source=source if source in (None, "client", "server", "synthetic_source") else "other",
        accepted_source_observations=accepted,
        positive_intervals=len(intervals),
        zero_intervals=zero,
        duplicates=duplicates,
        rollbacks=rollbacks,
        span_s=None if span is None else round(span, 9),
        frequency_hz=None if frequency is None else round(frequency, 4),
        median_ms=None if not ms else round(median, 3),
        p95_ms=None if not ms else round(_p95(ms), 3),
        max_ms=None if not ms else round(max(ms), 3),
    )


def read_jsonl(path):
    with Path(path).open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line, object_pairs_hook=unique)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) > 1:
        raise SystemExit("usage: python -B -m tools.observation_rate [JSONL]")
    records = read_jsonl(argv[0]) if argv else (
        json.loads(line, object_pairs_hook=unique) for line in sys.stdin if line.strip()
    )
    try:
        print(json.dumps(summarize(records), ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, OSError):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
