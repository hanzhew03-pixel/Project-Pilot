"""本地检查单个会话、单个采样端的 JSONL，不输出原始数据。"""
import argparse
from collections import Counter
import json
import math
import sys

FLAGS = ("grounded", "wall_running", "jump_pressed")
AXES = ("forward", "right")
FIELDS = {"version", "session", "source", "map", "seq", "time_s",
          "position", "velocity", *FLAGS, *AXES}


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def mixed_precision_unreliable(a, b):
    """整数与浮点混用时，整数无法被浮点精确表示则差值不可靠。"""
    if not ((type(a) is int and type(b) is float)
            or (type(a) is float and type(b) is int)):
        return False
    try:
        for value in (a, b):
            if type(value) is int and float(value) != value:
                return True
    except OverflowError:
        return True
    return False


def parse(line):
    try:
        row = json.loads(line, object_pairs_hook=unique)
        if not isinstance(row, dict) or row.keys() != FIELDS:
            raise ValueError
        if type(row["version"]) is not int or row["version"] != 1:
            raise ValueError
        if not isinstance(row["session"], str) or not row["session"].strip():
            raise ValueError
        if row["source"] not in ("server", "client") or row["map"] != "mp_angel_city":
            raise ValueError
        if type(row["seq"]) is not int or row["seq"] < 0:
            raise ValueError
        if not number(row["time_s"]) or row["time_s"] < 0:
            raise ValueError
        for field in ("position", "velocity"):
            v = row[field]
            if not isinstance(v, list) or len(v) != 3 or not all(map(number, v)):
                raise ValueError
        for field in FLAGS:
            if row[field] is not None and type(row[field]) is not bool:
                raise ValueError
        for field in AXES:
            if row[field] is not None and not number(row[field]):
                raise ValueError
    except (ValueError, OverflowError, RecursionError):
        raise ValueError("格式或字段值无效") from None
    return row


def iter_validated(lines):
    """逐行校验并产出单会话单端记录；错误只带行号和固定说明。"""
    previous = None
    for index, line in enumerate(lines):
        try:
            row = parse(line)
        except (ValueError, TypeError, OverflowError, RecursionError):
            raise ValueError(f"第 {index + 1} 行：格式或字段值无效") from None
        if row["seq"] != index:
            raise ValueError(f"第 {index + 1} 行：序号缺失、重复或乱序")
        if previous is not None:
            if any(row[k] != previous[k] for k in ("source", "session")):
                raise ValueError(f"第 {index + 1} 行：混入其他会话或采样端")
            if row["time_s"] <= previous["time_s"]:
                raise ValueError(f"第 {index + 1} 行：游戏时间倒退或重复")
            if mixed_precision_unreliable(
                row["time_s"], previous["time_s"]
            ):
                raise ValueError(
                    f"第 {index + 1} 行：时间间隔无法可靠表示"
                )
            delta = row["time_s"] - previous["time_s"]
            if not math.isfinite(delta) or delta <= 0:
                raise ValueError(
                    f"第 {index + 1} 行：时间间隔无法可靠表示"
                )
        yield row
        previous = row


def validated_span(first, last):
    if mixed_precision_unreliable(last["time_s"], first["time_s"]):
        raise ValueError("时间跨度无法可靠表示")
    span = last["time_s"] - first["time_s"]
    if not math.isfinite(span) or span <= 0:
        raise ValueError("时间跨度无法可靠表示")
    return span


def check(lines):
    previous = None
    first = None
    count = 0
    missing = Counter()
    landings = 0
    for row in iter_validated(lines):
        if first is None:
            first = row
        elif previous["grounded"] is False and row["grounded"] is True:
            landings += 1
        missing.update(k for k in (*FLAGS, *AXES) if row[k] is None)
        previous = row
        count += 1
    if previous is None or count < 2:
        raise ValueError("至少需要两条样本")
    return {"samples": count, "source": previous["source"],
            "duration_s": validated_span(first, previous),
            "landing_candidates": landings, "missing": dict(missing)}


class FixedArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "命令参数无效\n")


def main():
    parser = FixedArgumentParser(description=__doc__)
    parser.add_argument("file")
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            result = check(stream)
    except (OSError, UnicodeError):
        print("无法读取 UTF-8 文件")
        return 2
    except ValueError as error:
        print(error)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
