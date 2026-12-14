"""离线观测质量摘要；只处理内存中的单会话单端行，不读取文件。"""
from statistics import median

from tools.check_observations import AXES, FLAGS, parse

FIELDS = (*FLAGS, *AXES)


def summarize_quality(lines):
    """校验并汇总单会话、单端观测行；无效输入只返回通用错误。"""
    rows = []
    previous = None
    for index, line in enumerate(lines):
        try:
            row = parse(line)
        except (ValueError, TypeError, OverflowError, RecursionError):
            raise ValueError(f"第 {index + 1} 行：格式或字段值无效") from None
        if row["seq"] != index:
            raise ValueError(f"第 {index + 1} 行：序号缺失、重复或乱序")
        if previous is not None:
            if (row["source"] != previous["source"]
                    or row["session"] != previous["session"]):
                raise ValueError(f"第 {index + 1} 行：混入其他会话或采样端")
            if row["time_s"] <= previous["time_s"]:
                raise ValueError(f"第 {index + 1} 行：游戏时间倒退或重复")
        rows.append(row)
        previous = row

    if not rows:
        raise ValueError("至少需要一条样本")

    deltas = [
        current["time_s"] - prior["time_s"]
        for prior, current in zip(rows, rows[1:])
    ]
    if deltas:
        time_delta = {
            "min": min(deltas),
            "median": median(deltas),
            "max": max(deltas),
        }
    else:
        time_delta = {"min": None, "median": None, "max": None}

    longest_missing = {field: 0 for field in FIELDS}
    current_missing = {field: 0 for field in FIELDS}
    for row in rows:
        for field in FIELDS:
            if row[field] is None:
                current_missing[field] += 1
                longest_missing[field] = max(
                    longest_missing[field], current_missing[field]
                )
            else:
                current_missing[field] = 0

    landings = 0
    wall_run_starts = 0
    wall_run_ends = 0
    for prior, current in zip(rows, rows[1:]):
        if prior["grounded"] is False and current["grounded"] is True:
            landings += 1
        if prior["wall_running"] is False and current["wall_running"] is True:
            wall_run_starts += 1
        if prior["wall_running"] is True and current["wall_running"] is False:
            wall_run_ends += 1

    return {
        "samples": len(rows),
        "source": rows[0]["source"],
        "time_delta_s": time_delta,
        "longest_missing": longest_missing,
        "landing_candidates": landings,
        "wall_run_start_candidates": wall_run_starts,
        "wall_run_end_candidates": wall_run_ends,
        "jump_pressed_true_samples": sum(
            1 for row in rows if row["jump_pressed"] is True
        ),
    }
