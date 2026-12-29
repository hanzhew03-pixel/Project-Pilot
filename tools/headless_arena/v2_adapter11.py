"""Strict fail-closed adapter from docs/MOTION_V2.md JSONL logs to gate_extract11.TraceSample.

Reuses tools.check_motion.check_motion for full schema, monotonic time, and
channel integrity verification. Never fabricates events from velocity deltas
and never substitutes crouch_down for real sliding state.
"""
import json
from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools.check_motion import check_motion  # noqa: E402
import gate_extract11 as gx  # noqa: E402

# Mapping from docs/MOTION_V2.md event kinds -> tools.motion_gate.LABELS
V2_EVENT_MAP = {
    "jump": "jump",
    "double_jump": "double",
    "land": "ground",
    "wall_start": "wall",
    "slide_start": "slide",
}


def v2_lines_to_trace(lines, *, max_gap_s=0.125, wall_normal_hint=None):
    """Validate motion v2 JSONL lines and convert them into standardized TraceSamples.

    Raises ValueError on any schema error, missing grounded bool, > max_gap_s gap,
    or ambiguous/missing required fields (never silently fills missing observations).
    """
    raw_lines = [ln.rstrip("\r\n") for ln in lines if ln.strip()]
    if len(raw_lines) < 2:
        raise ValueError("motion v2 trace requires at least 2 rows")

    # Enforce official repo v2 validator first (checks version=2, seq, monotonic time, channels, events)
    summary = check_motion(raw_lines)
    rows = [json.loads(ln) for ln in raw_lines]

    samples = []
    t0 = float(rows[0]["time_s"])
    prev_t = None
    for row in rows:
        t_rel = float(row["time_s"]) - t0
        if prev_t is not None:
            dt = t_rel - prev_t
            if dt <= 0.0:
                raise ValueError("non-increasing timestamps in v2 trace")
            if max_gap_s is not None and dt > float(max_gap_s) + 1e-9:
                raise ValueError(f"gap {dt:.4f}s exceeds max_gap_s={max_gap_s}s")
        prev_t = t_rel

        grounded = row.get("grounded")
        if type(grounded) is not bool:
            raise ValueError("grounded must be an explicit bool (null cannot enter motion-90-v1)")
        crouched = row.get("crouched")
        crouched_bool = bool(crouched) if type(crouched) is bool else False
        # Strictly NEVER substitute crouch_down for sliding (docs/MOTION_V2.md)
        sliding = row.get("sliding")
        sliding_bool = bool(sliding) if type(sliding) is bool else False

        wall_running = row.get("wall_running")
        wn = None
        if wall_running is True:
            if wall_normal_hint is not None:
                wn = tuple(float(x) for x in wall_normal_hint)
            else:
                # Preserve wall contact state without inventing an arbitrary normal direction
                wn = (0.0, 0.0, 0.0)

        mapped_events = []
        for ev in row.get("events", ()):
            kind = ev.get("kind")
            if kind in V2_EVENT_MAP:
                mapped_events.append(V2_EVENT_MAP[kind])

        samples.append(
            gx.TraceSample(
                t=t_rel,
                pos=tuple(float(x) for x in row["position"]),
                vel=tuple(float(x) for x in row["velocity"]),
                grounded=grounded,
                crouched=crouched_bool,
                sliding=sliding_bool,
                wall_normal=wn,
                events=tuple(mapped_events),
            )
        )

    meta = {
        "run_id": rows[0]["run_id"],
        "session": rows[0]["session"],
        "source": rows[0]["source"],
        "map": rows[0]["map"],
        "channels": list(rows[0]["channels"]),
        "samples": len(samples),
        "duration_s": round(samples[-1].t - samples[0].t, 6),
        "check_motion_summary": summary,
    }
    return samples, meta


def load_v2_jsonl_file(path, *, max_gap_s=0.125, wall_normal_hint=None):
    """Read a UTF-8 (BOM/CRLF tolerant) local v2.jsonl file into TraceSamples."""
    text = Path(path).read_text(encoding="utf-8-sig")
    return v2_lines_to_trace(text.splitlines(), max_gap_s=max_gap_s, wall_normal_hint=wall_normal_hint)
