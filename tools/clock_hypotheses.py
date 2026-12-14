"""离线比较秒制与毫秒制原始时间假设，不生成 time_s。"""
from tools.check_clock import (
    CAPTURE_PER_TOLERANCE_NS,
    CAPTURE_RECEIVE_INTERVAL_NS,
    CAPTURE_SAMPLES,
    CAPTURE_TOTAL_TOLERANCE_NS,
    analyze,
)


def _evaluate(records, initial_issues, raw_interval, per_tolerance,
              total_tolerance):
    return analyze(
        records,
        initial_issues,
        mode="capture",
        expected_samples=CAPTURE_SAMPLES,
        expected_raw_interval=raw_interval,
        expected_receive_interval_ns=CAPTURE_RECEIVE_INTERVAL_NS,
        per_tolerance=per_tolerance,
        total_tolerance=total_tolerance,
        per_tolerance_ns=CAPTURE_PER_TOLERANCE_NS,
        total_tolerance_ns=CAPTURE_TOTAL_TOLERANCE_NS,
    )


def _summary(result):
    return {
        "reliable": bool(result["reliable"]),
        "issues": list(result["issues"]),
    }


def compare_clock_units(records, initial_issues):
    """独立评估两组单位假设；只有唯一通过者才给出候选标签。"""
    seconds = _evaluate(records, initial_issues, 1.0, 0.25, 1.0)
    milliseconds = _evaluate(
        records, initial_issues, 1000.0, 250.0, 1000.0
    )

    seconds_ok = bool(seconds["reliable"])
    milliseconds_ok = bool(milliseconds["reliable"])
    if seconds_ok and not milliseconds_ok:
        hypothesis = "seconds_candidate"
    elif milliseconds_ok and not seconds_ok:
        hypothesis = "milliseconds_candidate"
    else:
        hypothesis = "unknown"

    return {
        "seconds": _summary(seconds),
        "milliseconds": _summary(milliseconds),
        "hypothesis": hypothesis,
    }
