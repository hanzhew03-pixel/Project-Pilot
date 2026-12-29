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


def v2_lines_to_trace(lines, *, max_gap_s=0.125, wall_normal_hint=None,
                      require_button_channels=False):
    """Validate motion v2 JSONL lines and convert them into standardized TraceSamples.

    Raises ValueError on any schema error, reversed/duplicate callback timestamp,
    missing grounded bool, ambiguous null wall_running during ground/land contact,
    > max_gap_s gap, or missing button channels when require_button_channels=True
    (never silently fills missing observations or treats wall_touch as floor landing).
    """
    raw_lines = [ln.rstrip("\r\n") for ln in lines if ln.strip()]
    if len(raw_lines) < 2:
        raise ValueError("motion v2 trace requires at least 2 rows")

    # Enforce official repo v2 validator first (checks version=2, seq, monotonic time,
    # non-reversed in-row event timestamps, channels, and finite numbers).
    summary = check_motion(raw_lines)
    rows = [json.loads(ln) for ln in raw_lines]

    has_jump_press = "jump_press" in rows[0]["channels"]
    jump_down_null = 0
    crouch_down_null = 0
    wall_touch_reclassified = 0
    wall_kick_detected = 0
    event_times_rel = []

    samples = []
    t0 = float(rows[0]["time_s"])
    prev_t = None
    prev_wall_running = False
    for seq_idx, row in enumerate(rows):
        t_rel = float(row["time_s"]) - t0
        if prev_t is not None:
            dt = t_rel - prev_t
            if dt <= 0.0:
                raise ValueError("non-increasing timestamps in v2 trace")
            if max_gap_s is not None and dt > float(max_gap_s) + 1e-9:
                raise ValueError(f"gap {dt:.4f}s exceeds max_gap_s={max_gap_s}s")
        prev_t = t_rel

        if row.get("jump_down") is None:
            jump_down_null += 1
        if row.get("crouch_down") is None:
            crouch_down_null += 1
        if require_button_channels:
            if not has_jump_press or row.get("jump_down") is None or row.get("crouch_down") is None:
                raise ValueError("missing button timing channel/state (jump_press/jump_down/crouch_down)")

        grounded = row.get("grounded")
        if type(grounded) is not bool:
            raise ValueError("grounded must be an explicit bool (null cannot enter motion-90-v1)")
        crouched = row.get("crouched")
        crouched_bool = bool(crouched) if type(crouched) is bool else False
        # Strictly NEVER substitute crouch_down for sliding (docs/MOTION_V2.md)
        sliding = row.get("sliding")
        sliding_bool = bool(sliding) if type(sliding) is bool else False

        wall_running = row.get("wall_running")
        raw_events = row.get("events", ())
        has_land_event = any(ev.get("kind") == "land" for ev in raw_events)
        if type(wall_running) is not bool and (grounded or has_land_event):
            raise ValueError("ambiguous floor vs wall contact: wall_running is null while grounded/land is set")

        wn = None
        if wall_running is True:
            if wall_normal_hint is not None:
                wn = tuple(float(x) for x in wall_normal_hint)
            else:
                # Preserve wall contact state without inventing an arbitrary normal direction
                wn = (0.0, 0.0, 0.0)

        mapped_events = []
        raw_kinds = {ev.get("kind") for ev in raw_events}
        is_explicit_wall_kick = (
            prev_wall_running is True
            and wall_running is False
            and "wall_end" in raw_kinds
            and "jump" in raw_kinds
        )
        for ev in raw_events:
            kind = ev.get("kind")
            event_times_rel.append({
                "seq": seq_idx,
                "kind": str(kind),
                "t_rel": round(float(ev["time_s"]) - t0, 6),
            })
            if kind == "land" and wall_running is True:
                # Northstar reports wall_touch / land with wall_running=True and grounded=True.
                # Never misclassify wall contact as an ordinary floor landing!
                mapped_events.append("wall_touch")
                wall_touch_reclassified += 1
            elif kind == "jump" and is_explicit_wall_kick:
                # Northstar v2 emits explicit wall_end + jump callbacks on wall kick (no separate kick channel).
                mapped_events.append("kick")
                wall_kick_detected += 1
            elif kind in V2_EVENT_MAP:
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
        prev_wall_running = (wall_running is True)

    meta = {
        "run_id": rows[0]["run_id"],
        "session": rows[0]["session"],
        "source": rows[0]["source"],
        "map": rows[0]["map"],
        "channels": list(rows[0]["channels"]),
        "samples": len(samples),
        "duration_s": round(samples[-1].t - samples[0].t, 6),
        "wall_touch_reclassified": wall_touch_reclassified,
        "wall_kick_detected": wall_kick_detected,
        "event_times_rel": event_times_rel,
        "missing_button_fields": {
            "jump_down_null": jump_down_null,
            "crouch_down_null": crouch_down_null,
            "has_jump_press_channel": has_jump_press,
        },
        "check_motion_summary": summary,
    }
    return samples, meta


def load_v2_jsonl_file(path, *, max_gap_s=0.125, wall_normal_hint=None,
                       require_button_channels=False):
    """Read a UTF-8 (BOM/CRLF tolerant) local v2.jsonl file into TraceSamples."""
    text = Path(path).read_text(encoding="utf-8-sig")
    return v2_lines_to_trace(
        text.splitlines(),
        max_gap_s=max_gap_s,
        wall_normal_hint=wall_normal_hint,
        require_button_channels=require_button_channels,
    )
