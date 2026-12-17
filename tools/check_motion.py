"""离线检查单段动作观测 v2。只输出汇总，不驱动输入或改写归档。"""
from collections import Counter
import json
from math import fsum
import sys

from tools.check_observations import FIELDS, number, parse, unique, validated_span

COMMON = FIELDS - {"version", "jump_pressed"}
ANGLES = {"yaw_deg": 180, "pitch_deg": 90}
STATES = {"jump_down", "crouch_down", "crouched", "sliding"}
REQUIRED = {"jump", "double_jump", "land", "wall_start", "wall_end"}
CHANNELS = REQUIRED | {"jump_press", "slide_start", "slide_end"}
KEYS = COMMON | STATES | ANGLES.keys() | {"version", "run_id", "channels", "events"}


def _frame(line):
    row = json.loads(line, object_pairs_hook=unique)
    if (not isinstance(row, dict) or row.keys() != KEYS
            or type(row["version"]) is not int or row["version"] != 2):
        raise ValueError
    # 用原校验器检查共有字段。投影仅供验证，绝不从回调推断按键。
    common = {k: row[k] for k in COMMON}
    parse(json.dumps(dict(common, version=1, jump_pressed=None), allow_nan=False))
    if not isinstance(row["run_id"], str) or not row["run_id"].strip():
        raise ValueError
    for key, limit in ANGLES.items():
        v = row[key]
        if v is not None and (not number(v) or abs(v) > limit):
            raise ValueError
    for key in STATES:
        if row[key] is not None and type(row[key]) is not bool:
            raise ValueError
    channels = row["channels"]
    if (not isinstance(channels, list) or not set(channels) <= CHANNELS
            or len(channels) != len(set(channels)) or not isinstance(row["events"], list)):
        raise ValueError
    return row


def iter_motion(lines):
    """事件按回调入队顺序编号。同一引擎帧可有多个事件。"""
    prev = None
    next_id = 0
    for index, line in enumerate(lines):
        try:
            row = _frame(line)
            if row["seq"] != index:
                raise ValueError
            if prev is None:
                if row["events"]:
                    raise ValueError
            else:
                if any(prev[k] != row[k] for k in ("run_id", "session", "source")):
                    raise ValueError
                if set(prev["channels"]) != set(row["channels"]):
                    raise ValueError
                validated_span(prev, row)
                floor = prev["time_s"]
                for event in row["events"]:
                    if not isinstance(event, dict) or event.keys() != {"id", "kind", "time_s"}:
                        raise ValueError
                    t = event["time_s"]
                    if (type(event["id"]) is not int or event["id"] != next_id
                            or event["kind"] not in row["channels"]
                            or not number(t) or not floor <= t <= row["time_s"]):
                        raise ValueError
                    floor = t
                    next_id += 1
        except (ValueError, ArithmeticError, TypeError, RecursionError):
            raise ValueError(f"第 {index + 1} 行：动作字段、批次或时序无效") from None
        yield row
        prev = row


def _classify(a, b):
    if b["time_s"] - a["time_s"] > .125:
        return "gap"
    if any(r[k] is not False for r in (a, b) for k in ("grounded", "wall_running")):
        return "ground_wall_or_unknown"
    if any(r["sliding"] is True for r in (a, b)):
        return "slide"
    if b["events"]:
        return "event"
    if not REQUIRED.issubset(b["channels"]):
        return "unknown_channels"
    return "candidate"


def check_motion(lines):
    prev = None
    samples = 0
    counts, pairs = Counter(), Counter()
    missing = Counter()
    turns = []
    for row in iter_motion(lines):
        samples += 1
        counts.update(e["kind"] for e in row["events"])
        missing.update(k for k in (*ANGLES, *STATES) if row[k] is None)
        if prev is not None:
            group = _classify(prev, row)
            pairs[group] += 1
            if group == "candidate" and None not in (prev["yaw_deg"], row["yaw_deg"]):
                delta = (row["yaw_deg"] - prev["yaw_deg"] + 180) % 360 - 180
                turns.append(abs(delta))
        prev = row
    if samples < 2:
        raise ValueError("至少需要两条样本")
    return {
        "samples": samples,
        "missing": {k: missing[k] for k in sorted(STATES | ANGLES.keys())},
        "events": {k: counts[k] if k in prev["channels"] else None for k in sorted(CHANNELS)},
        "pairs": {k: pairs[k] for k in ("gap", "ground_wall_or_unknown", "slide", "event",
                                        "unknown_channels", "candidate")},
        "candidate_yaw_pairs": len(turns),
        "mean_abs_yaw_delta_deg": fsum(turns) / len(turns) if turns else None,
    }


def main():
    if len(sys.argv) != 2:
        return 2
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as stream:
            result = check_motion(stream)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
    except (OSError, UnicodeError):
        print("无法读取 UTF-8 动作文件", file=sys.stderr)
        return 2
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
