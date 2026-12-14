"""离线校验 PP_CLOCK_V1 诊断行，不读取游戏、不转换 time_s。"""
import argparse
from collections.abc import Callable, Iterable
import json
import math
import time

MARKER = "PP_CLOCK_V1 "
FIELDS = {"run", "seq", "time_raw"}
NS_PER_SECOND = 1_000_000_000

# 合成 30 秒验证的明确参数：31 条、每秒 1 条、每段 ±0.25 秒、总跨度 ±1 秒。
CAPTURE_SAMPLES = 31
CAPTURE_RECEIVE_INTERVAL_NS = 1_000_000_000
CAPTURE_PER_TOLERANCE_NS = 250_000_000
CAPTURE_TOTAL_TOLERANCE_NS = 1_000_000_000


def finite_number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, ValueError):
        return False


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("重复 JSON 键")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("非有限 JSON 常量")


def parse_line(line: str):
    """只解析带标记的行；不是标记行返回 None。"""
    if not line.startswith(MARKER):
        return None
    payload = line[len(MARKER):].strip()
    if not payload:
        raise ValueError("空诊断行")
    try:
        row = json.loads(
            payload,
            object_pairs_hook=unique_pairs,
            parse_constant=reject_constant,
        )
    except (json.JSONDecodeError, UnicodeError, ValueError):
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
            "received_ns": clock(),
        })
    return records, issues


def _raw_tolerance_issues(records, expected, per_tolerance, total_tolerance, issues):
    if len(records) < 2:
        return
    for previous, current in zip(records, records[1:]):
        try:
            delta = current["time_raw"] - previous["time_raw"]
            bad = not finite_number(delta) or abs(delta - expected) > per_tolerance
        except (OverflowError, TypeError, ValueError):
            bad = True
        if bad:
            issues.append("raw_interval_out_of_tolerance")
            break

    try:
        total = records[-1]["time_raw"] - records[0]["time_raw"]
        bad = (not finite_number(total)
               or abs(total - expected * (len(records) - 1)) > total_tolerance)
    except (OverflowError, TypeError, ValueError):
        bad = True
    if bad:
        issues.append("raw_span_out_of_tolerance")


def _capture_interval_issues(records, expected_ns, per_ns, total_ns, issues):
    if len(records) < 2:
        return
    intervals = [current["received_ns"] - previous["received_ns"]
                 for previous, current in zip(records, records[1:])]
    if any(interval <= 0 for interval in intervals):
        issues.append("receive_batched_or_zero_interval")
    if any(abs(interval - expected_ns) > per_ns for interval in intervals):
        issues.append("receive_interval_out_of_tolerance")
    total = records[-1]["received_ns"] - records[0]["received_ns"]
    if abs(total - expected_ns * (len(records) - 1)) > total_ns:
        issues.append("receive_span_out_of_tolerance")


def analyze(
    records: list[dict],
    initial_issues: list[str] | None = None,
    *,
    mode: str = "replay",
    expected_samples: int | None = None,
    expected_raw_interval: float | None = None,
    expected_receive_interval_ns: int | None = None,
    per_tolerance: float | None = None,
    total_tolerance: float | None = None,
    per_tolerance_ns: int | None = None,
    total_tolerance_ns: int | None = None,
):
    """解析后的纯计算；不生成 time_s。"""
    issues = list(initial_issues or [])
    if mode not in {"replay", "capture"}:
        raise ValueError("mode 无效")

    count = len(records)
    raw_increment = None
    receive_span_ns = None
    ratio = None

    if count < 2:
        issues.append("insufficient_data")
    else:
        try:
            raw_increment = records[-1]["time_raw"] - records[0]["time_raw"]
        except (OverflowError, TypeError, ValueError):
            issues.append("nonfinite_raw_increment")
        if raw_increment is not None and not finite_number(raw_increment):
            raw_increment = None
            issues.append("nonfinite_raw_increment")

        try:
            receive_span_ns = records[-1]["received_ns"] - records[0]["received_ns"]
        except (OverflowError, TypeError, ValueError):
            receive_span_ns = None
            issues.append("receive_span_invalid")

    if expected_samples is not None and count != expected_samples:
        issues.append("sample_count_mismatch")

    if mode == "replay":
        # 文件回放没有真实采集时长；读取耗时不能当作接收跨度。
        issues.append("replay_without_capture_time")
        receive_span_ns = None
        ratio = None
    else:
        required = (expected_samples, expected_raw_interval,
                    expected_receive_interval_ns, per_tolerance,
                    total_tolerance, per_tolerance_ns, total_tolerance_ns)
        if any(value is None for value in required):
            issues.append("capture_parameters_missing")
        else:
            _raw_tolerance_issues(
                records, expected_raw_interval, per_tolerance,
                total_tolerance, issues
            )
            _capture_interval_issues(
                records, expected_receive_interval_ns, per_tolerance_ns,
                total_tolerance_ns, issues
            )
            if receive_span_ns is not None and receive_span_ns > 0 and raw_increment is not None:
                try:
                    ratio = raw_increment / (receive_span_ns / NS_PER_SECOND)
                except (OverflowError, ZeroDivisionError, TypeError):
                    ratio = None
                    issues.append("nonfinite_ratio")
                if ratio is not None and not finite_number(ratio):
                    ratio = None
                    issues.append("nonfinite_ratio")

    expected = list(range(count))
    if [row["seq"] for row in records] != expected:
        issues.append("seq_missing_duplicate_or_out_of_order")
    for previous, current in zip(records, records[1:]):
        if current["time_raw"] < previous["time_raw"]:
            issues.append("time_regression")
        elif current["time_raw"] == previous["time_raw"]:
            issues.append("time_duplicate")
        if mode == "capture" and current["received_ns"] < previous["received_ns"]:
            issues.append("receive_regression")

    return {
        "run": records[0].get("run") if records and "run" in records[0] else None,
        "mode": mode,
        "samples": count,
        "raw_increment": raw_increment,
        "receive_span_ns": receive_span_ns,
        "ratio_raw_per_second": ratio,
        "reliable": not issues,
        "issues": sorted(set(issues)),
    }


def check(
    lines: Iterable[str],
    run: str,
    clock: Callable[[], int] = time.monotonic_ns,
    *,
    mode: str = "replay",
    expected_samples: int | None = None,
    expected_raw_interval: float | None = None,
    expected_receive_interval_ns: int | None = None,
    per_tolerance: float | None = None,
    total_tolerance: float | None = None,
    per_tolerance_ns: int | None = None,
    total_tolerance_ns: int | None = None,
):
    records, issues = read_records(lines, run, clock)
    summary = analyze(
        records, issues, mode=mode, expected_samples=expected_samples,
        expected_raw_interval=expected_raw_interval,
        expected_receive_interval_ns=expected_receive_interval_ns,
        per_tolerance=per_tolerance, total_tolerance=total_tolerance,
        per_tolerance_ns=per_tolerance_ns, total_tolerance_ns=total_tolerance_ns,
    )
    summary["run"] = run
    return summary


def check_capture_30s(
    lines: Iterable[str],
    run: str,
    clock: Callable[[], int],
    *,
    expected_raw_interval: float = 1.0,
    raw_per_tolerance: float = 0.25,
    raw_total_tolerance: float = 1.0,
):
    """合成 30 秒计时验证；参数固定为 31 条、1 秒间隔和指定容差。"""
    return check(
        lines, run, clock,
        mode="capture",
        expected_samples=CAPTURE_SAMPLES,
        expected_raw_interval=expected_raw_interval,
        expected_receive_interval_ns=CAPTURE_RECEIVE_INTERVAL_NS,
        per_tolerance=raw_per_tolerance,
        total_tolerance=raw_total_tolerance,
        per_tolerance_ns=CAPTURE_PER_TOLERANCE_NS,
        total_tolerance_ns=CAPTURE_TOTAL_TOLERANCE_NS,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--run", required=True)
    parser.add_argument("--expected-samples", type=int)
    args = parser.parse_args()
    try:
        with open(args.file, encoding="utf-8-sig") as stream:
            # CLI 读取的是已有文件，只能回放，不能把读取耗时当作采集时长。
            summary = check(
                stream, args.run, mode="replay",
                expected_samples=args.expected_samples,
            )
    except (OSError, UnicodeError):
        print("无法读取 UTF-8 文件")
        return 2
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0 if summary["reliable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
