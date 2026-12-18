"""Offline local-read vs independent source-update comparison.

Consumes caller-supplied single-segment records only; does not access the game
or claim any engine API. Base observation fields and local timestamp cadence
come from observation_rate.summarize. Two additional caller-supplied fields are
required on every record:

- state_origin: server_snapshot, local_prediction, interpolation or unknown.
- source_update: nonnegative integer opaque source revision for server_snapshot;
  null or an ignored integer for other origins.

Only accepted records tagged server_snapshot with a monotonic independent
source_update marker count toward server_source_updates (including the first
snapshot). server_marker_advances excludes that baseline and counts observed
increases, not the size of jumps or a server-clock rate. The marker must be
supplied independently of local seq and local time. Local read counts are not
server state updates; payload equality is never used to infer freshness.
Predicted, interpolated and unknown-origin records are never counted as new
server state. Same marker with a different server state, or mixed segments,
is rejected. Client and server records must be summarized separately.
"""
import json
import sys
from pathlib import Path

if __package__:
    from .check_observations import unique
    from .observation_rate import summarize
else:  # Direct invocation via python tools/observation_freshness.py
    from check_observations import unique
    from observation_rate import summarize

ORIGINS = ("server_snapshot", "local_prediction", "interpolation", "unknown")


def _state(record):
    return (
        float(record["time_s"]),
        tuple(record["position"]),
        tuple(record["velocity"]),
        record["grounded"],
    )


def _extra(record):
    origin = record.get("state_origin")
    if origin not in ORIGINS:
        raise ValueError("invalid state_origin")
    if "source_update" not in record:
        raise ValueError("missing source_update")
    marker = record["source_update"]
    if marker is not None and (type(marker) is not int or marker < 0):
        raise ValueError("invalid source_update")
    if origin == "server_snapshot" and marker is None:
        raise ValueError("missing source_update for server_snapshot")
    return origin, marker


def summarize_freshness(records):
    """Compare local read cadence with caller-declared source markers."""
    rows = list(records)
    local = summarize(rows)
    seen = {}
    source_states = {}
    last_seq = None
    last_time = None
    last_update = None
    counts = dict(
        server_snapshot_reads=0,
        server_source_updates=0,
        server_update_holds=0,
        source_update_rollbacks=0,
        predicted_reads=0,
        interpolated_reads=0,
        unknown_origin_reads=0,
    )
    for record in rows:
        origin, marker = _extra(record)
        state = _state(record)
        seq = record["seq"]
        full = state + (origin, marker)
        if seq in seen:
            if seen[seq] != full:
                raise ValueError("conflicting observation for sequence")
            continue
        seen[seq] = full
        # Marker identity is a property of the entire input segment. Validate
        # even out-of-order reads, but never use them to advance the counters.
        if origin == "server_snapshot":
            payload = state[1:]
            previous = source_states.get(marker)
            if previous is not None and previous != payload:
                raise ValueError("conflicting state for source update")
            source_states[marker] = payload
        if last_seq is not None and seq <= last_seq:
            continue
        if last_time is not None and state[0] < last_time:
            continue
        last_seq = seq
        last_time = state[0]
        if origin == "server_snapshot":
            counts["server_snapshot_reads"] += 1
            if last_update is None or marker > last_update:
                counts["server_source_updates"] += 1
                last_update = marker
            elif marker == last_update:
                counts["server_update_holds"] += 1
            else:
                counts["source_update_rollbacks"] += 1
        elif origin == "local_prediction":
            counts["predicted_reads"] += 1
        elif origin == "interpolation":
            counts["interpolated_reads"] += 1
        else:
            counts["unknown_origin_reads"] += 1
    total_origins = sum(
        (
            counts["server_snapshot_reads"],
            counts["predicted_reads"],
            counts["interpolated_reads"],
            counts["unknown_origin_reads"],
        )
    )
    if total_origins != local["accepted_source_observations"]:
        raise ValueError("internal accounting mismatch")
    updates = counts["server_source_updates"]
    result = {
        "source": local["source"],
        "input_records": len(rows),
        "local_reads": local["accepted_source_observations"],
        "local_positive_intervals": local["positive_intervals"],
        "local_zero_intervals": local["zero_intervals"],
        "local_duplicates": local["duplicates"],
        "local_rollbacks": local["rollbacks"],
        "local_span_s": local["span_s"],
        "local_frequency_hz": local["frequency_hz"],
        "local_median_ms": local["median_ms"],
        "local_p95_ms": local["p95_ms"],
        "local_max_ms": local["max_ms"],
        "server_snapshot_reads": counts["server_snapshot_reads"],
        "server_source_updates": updates,
        "server_marker_advances": max(0, updates - 1),
        "server_update_holds": counts["server_update_holds"],
        "source_update_rollbacks": counts["source_update_rollbacks"],
        "predicted_reads": counts["predicted_reads"],
        "interpolated_reads": counts["interpolated_reads"],
        "unknown_origin_reads": counts["unknown_origin_reads"],
    }
    result["local_reads_per_source_update"] = (
        round(result["local_reads"] / updates, 4) if updates else None
    )
    return result


def read_jsonl(path):
    with Path(path).open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line, object_pairs_hook=unique)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) > 1:
        raise SystemExit("usage: python -B -m tools.observation_freshness [JSONL]")
    records = read_jsonl(argv[0]) if argv else (
        json.loads(line, object_pairs_hook=unique) for line in sys.stdin if line.strip()
    )
    try:
        print(json.dumps(summarize_freshness(records), ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, OSError):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
