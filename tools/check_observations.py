"""本地检查单个会话、单个采样端的 JSONL，不输出原始数据。"""
import argparse
from collections import Counter
import json
import math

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


def check(lines):
    previous = None
    missing = Counter()
    landings = 0
    for index, line in enumerate(lines):
        try:
            row = parse(line)
            if row["seq"] != index:
                raise ValueError("序号缺失、重复或乱序")
            if previous is not None:
                if any(row[k] != previous[k] for k in ("source", "session")):
                    raise ValueError("混入其他会话或采样端")
                if row["time_s"] <= previous["time_s"]:
                    raise ValueError("游戏时间倒退或重复")
                if previous["grounded"] is False and row["grounded"] is True:
                    landings += 1
            else:
                start = row["time_s"]
            missing.update(k for k in (*FLAGS, *AXES) if row[k] is None)
            previous = row
        except ValueError as error:
            raise ValueError(f"第 {index + 1} 行：{error}") from None
    if previous is None or previous["seq"] == 0:
        raise ValueError("至少需要两条样本")
    return {"samples": previous["seq"] + 1, "source": previous["source"],
            "duration_s": previous["time_s"] - start,
            "landing_candidates": landings, "missing": dict(missing)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
