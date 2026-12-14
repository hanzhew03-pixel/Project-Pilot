"""离线校验 PP_CLOCK_V1 诊断行，不读取游戏、不转换 time_s。"""
import argparse
from collections.abc import Callable, Iterable
import json
import math
import time

MARKER = "PP_CLOCK_V1 "
FIELDS = {"run", "seq", "time_raw"}


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def parse_line(line: str):
    """只解析带标记的行；不是标记行返回 None。"""
    if not line.startswith(MARKER):
        return None
    payload = line[len(MARKER):].strip()
    if not payload:
        raise ValueError("空诊断行")
    try:
        row = json.loads(payload)
    except (json.JSONDecodeError, UnicodeError):
        raise ValueError("诊断 JSON 无效") from None
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("诊断字段集合无效")
    if not isinstance(row["run"], str) or not row["run"].strip():
        raise ValueError("run 必须是非空字符串")
    if type(row["seq"]) is not int or row["seq"] < 0:
        raise ValueError("seq 必须是从 0 开始的整数")
    if not finite_number(row["time_raw"]):
        raise ValueError("time_raw 必须是有限数值")
    return row


def read_records(
    lines: Iterable[str],
    run: str,
    clock: Callable[[], int] = time.monotonic_ns,
):
    """读取指定批次并附加独立接收时刻；不保存原始行。"""
    records = []
    issues = []
    for line in lines:
        if not line.startswith(MARKER):
            continue
        received_ns = clock()
        try:
            row = parse_line(line)
        except ValueError:
            issues.append("invalid_or_truncated_record")
            continue
        if row["run"] != run:
            continue
        records.append({
            "seq": row["seq"],
            "time_raw": row["time_raw"],
            "received_ns": received_ns,
        })
    return records, issues


def analyze(records: list[dict], initial_issues: list[str] | None = None):
    """解析后的纯计算；输出原始增量、接收跨度和比值，不生成 time_s。"""
    issues = list(initial_issues or [])
    count = len(records)
    if count < 2:
        issues.append("insufficient_data")
        raw_increment = None
        receive_span_ns = None
        ratio = None
    else:
        raw_increment = records[-1]["time_raw"] - records[0]["time_raw"]
        receive_span_ns = records[-1]["received_ns"] - records[0]["received_ns"]
        ratio = (raw_increment / (receive_span_ns / 1_000_000_000)
                 if receive_span_ns > 0 else None)

    expected = list(range(count))
    if [row["seq"] for row in records] != expected:
        issues.append("seq_missing_duplicate_or_out_of_order")

    for previous, current in zip(records, records[1:]):
        if current["time_raw"] < previous["time_raw"]:
            issues.append("time_regression")
        elif current["time_raw"] == previous["time_raw"]:
            issues.append("time_duplicate")
        if current["received_ns"] < previous["received_ns"]:
            issues.append("receive_regression")
        elif current["received_ns"] == previous["received_ns"]:
            issues.append("receive_batched_or_zero_interval")

    return {
        "run": records[0].get("run") if records and "run" in records[0] else None,
        "samples": count,
        "raw_increment": raw_increment,
        "receive_span_ns": receive_span_ns,
        "ratio_raw_per_second": ratio,
        "reliable": not issues,
        "issues": sorted(set(issues)),
    }


def check(lines: Iterable[str], run: str, clock: Callable[[], int] = time.monotonic_ns):
    records, issues = read_records(lines, run, clock)
    summary = analyze(records, issues)
    summary["run"] = run
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            summary = check(stream, args.run)
    except (OSError, UnicodeError):
        print("无法读取 UTF-8 文件")
        return 2
    print(json.dumps(summary, sort_keys=True))
    return 0 if summary["reliable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
