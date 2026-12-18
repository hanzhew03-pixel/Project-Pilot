"""Write local, causal motion records alongside a validated v1 or v2 segment."""
import argparse
import json
from math import atan2, degrees, hypot
from pathlib import Path

from tools.check_motion import iter_motion
from tools.check_observations import iter_validated, number, unique

EXTRA = {"session", "seq", "time_s", "eye_raw", "jump_down", "crouched"}


def extra_row(line, row):
    extra = json.loads(line, object_pairs_hook=unique)
    if (not isinstance(extra, dict) or set(extra) != EXTRA
            or type(extra["seq"]) is not int or not number(extra["time_s"])
            or any(extra[k] != row[k] for k in ("session", "seq", "time_s"))
            or not isinstance(extra["eye_raw"], list) or len(extra["eye_raw"]) != 3
            or not all(map(number, extra["eye_raw"]))
            or any(type(extra[k]) is not bool for k in ("jump_down", "crouched"))):
        raise ValueError("extra record mismatch")
    return extra


def rate(a, b, dt):
    if a is None or b is None:
        return None
    return ((b-a+180) % 360-180) / dt


def records(lines, version=1, extra=None, jump_batch=False):
    if version not in (1, 2) or (extra is not None and version != 1):
        raise ValueError("unsupported format")
    extras = iter(extra) if extra is not None else None
    prev = None
    since = {}
    last_floor = None
    for row in (iter_validated if version == 1 else iter_motion)(lines):
        if prev is None:
            start = row["time_s"]
        now = row["time_s"]
        if jump_batch and now-start >= 19.5:
            return  # Stop before the first reserved slot.
        if extras is not None:
            if row["source"] != "server":
                raise ValueError("server required")
            row = row | extra_row(next(extras, ""), row)
        pos, vel = row["position"], row["velocity"]
        speed = hypot(*vel[:2])
        heading = degrees(atan2(vel[1], vel[0])) if speed > 1 else None
        dt = now-prev["time_s"] if prev else None
        valid = dt is not None and (.012 <= dt <= .021 if jump_batch else dt <= .125)
        changes = {}
        if not valid:
            since.clear()
            last_floor = None
        for key in ("grounded", "wall_running", "crouched", "sliding",
                    "jump_down", "crouch_down", "forward", "right"):
            value = row.get(key)
            old = prev.get(key) if valid else None
            if old is not None and value is not None and value != old:
                changes[key] = [old, value]
            if value is None:
                since.pop(key, None)
            elif old != value:
                since[key] = now
        if row["grounded"] is True:
            last_floor = pos[2]
        elif row["grounded"] is None:
            last_floor = None
        d = dict(dt_s=dt, interval_ok=valid, speed_xy=speed, speed_xyz=hypot(*vel),
                 heading_deg=heading, displacement_xyz=None, acceleration_xyz=None,
                 delta_speed_xy=None, speed_rate_xy=None, heading_rate_deg_s=None,
                 along_accel=None, lateral_accel=None,
                 yaw_rate_deg_s=None, pitch_rate_deg_s=None, sampled_changes=changes,
                 observed_state_s={k: now-t for k, t in since.items()},
                 z_from_last_ground=None if last_floor is None else pos[2]-last_floor)
        if valid:
            delta = speed-hypot(*prev["velocity"][:2])
            d.update(displacement_xyz=[b-a for a, b in zip(prev["position"], pos)],
                     acceleration_xyz=[(b-a)/dt for a, b in zip(prev["velocity"], vel)],
                     delta_speed_xy=delta, speed_rate_xy=delta/dt,
                     heading_rate_deg_s=rate(old_heading, heading, dt),
                     yaw_rate_deg_s=rate(prev.get("yaw_deg"), row.get("yaw_deg"), dt))
            vx, vy = prev["velocity"][:2]
            if old_heading is not None:
                ax, ay = d["acceleration_xyz"][:2]
                d["along_accel"] = (vx*ax + vy*ay)/hypot(vx, vy)
                d["lateral_accel"] = (vx*ay - vy*ax)/hypot(vx, vy)
            if row.get("pitch_deg") is not None and prev.get("pitch_deg") is not None:
                d["pitch_rate_deg_s"] = (row["pitch_deg"]-prev["pitch_deg"])/dt
        yield dict(schema="pilot.motion.1", observed=row, derived=d)
        prev, old_heading = row, heading
    if prev is None or (extras is not None and next(extras, None) is not None):
        raise ValueError("empty or unmatched segment")


def save(lines, path, **options):
    # Validate everything before creating the exclusive output file.
    data = [json.dumps(r, allow_nan=False, separators=(",", ":")) for r in records(lines, **options)]
    with Path(path).open("x", encoding="utf-8") as out:
        out.writelines(s + "\n" for s in data)
    return len(data)


if __name__ == "__main__":
    from contextlib import ExitStack
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--version", type=int, choices=[1, 2], default=1)
    p.add_argument("--extra")
    p.add_argument("--jump-batch", action="store_true")
    args = p.parse_args()
    try:
        with ExitStack() as stack:
            def read(path):
                return stack.enter_context(open(path, encoding="utf-8-sig"))
            print(save(read(args.source), args.output, version=args.version,
                       extra=read(args.extra) if args.extra else None, jump_batch=args.jump_batch))
    except (OSError, ValueError, TypeError, ArithmeticError, RecursionError) as exc:
        p.exit(2, f"recording failed: {type(exc).__name__}\n")
