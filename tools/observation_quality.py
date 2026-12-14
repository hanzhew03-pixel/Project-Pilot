"""离线观测质量摘要；只处理内存中的单会话单端行，不读取文件。"""
from statistics import median

from tools.check_observations import (
    AXES,
    FLAGS,
    iter_validated,
    validated_span,
)

FIELDS = (*FLAGS, *AXES)


def summarize_quality(lines):
    """校验并单遍汇总；只为中位数保留间隔列表，不缓存轨迹。"""
    first = None
    previous = None
    samples = 0
    deltas = []
    longest_missing = {field: 0 for field in FIELDS}
    current_missing = {field: 0 for field in FIELDS}
    landings = 0
    wall_run_starts = 0
    wall_run_ends = 0
    jump_pressed_true = 0

    for row in iter_validated(lines):
        if first is None:
            first = row
        else:
            deltas.append(row["time_s"] - previous["time_s"])
            if previous["grounded"] is False and row["grounded"] is True:
                landings += 1
            if (previous["wall_running"] is False
                    and row["wall_running"] is True):
                wall_run_starts += 1
            if (previous["wall_running"] is True
                    and row["wall_running"] is False):
                wall_run_ends += 1
        for field in FIELDS:
            if row[field] is None:
                current_missing[field] += 1
                longest_missing[field] = max(
                    longest_missing[field], current_missing[field]
                )
            else:
                current_missing[field] = 0
        if row["jump_pressed"] is True:
            jump_pressed_true += 1
        previous = row
        samples += 1

    if samples == 0:
        raise ValueError("至少需要一条样本")
    if samples > 1:
        validated_span(first, previous)

    if deltas:
        time_delta = {
            "min": min(deltas),
            "median": median(deltas),
            "max": max(deltas),
        }
    else:
        time_delta = {"min": None, "median": None, "max": None}

    return {
        "samples": samples,
        "source": first["source"],
        "time_delta_s": time_delta,
        "longest_missing": longest_missing,
        "landing_candidates": landings,
        "wall_run_start_candidates": wall_run_starts,
        "wall_run_end_candidates": wall_run_ends,
        "jump_pressed_true_samples": jump_pressed_true,
    }
