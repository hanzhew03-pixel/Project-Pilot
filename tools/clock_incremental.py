"""只读增量读取 logs/ 下的合成 PP_CLOCK_V1 文件，不接触真实游戏日志。"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import time

from tools.check_clock import (
    CAPTURE_PER_TOLERANCE_NS,
    CAPTURE_RECEIVE_INTERVAL_NS,
    CAPTURE_SAMPLES,
    CAPTURE_TOTAL_TOLERANCE_NS,
    MARKER,
    NS_PER_SECOND,
    analyze,
    parse_line,
)
from tools.clock_log_adapter import parse_server_line
from tools.clock_hypotheses import compare_clock_units

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGS_DIR = (PROJECT_ROOT / "logs").resolve()
SYNTHETIC_PREFIX = "pp_clock_synthetic_"
SYNTHETIC_SUFFIX = ".jsonl"
SERVER_LOG_ERROR = "invalid_server_log_record"


def synthetic_file_path(path, *, must_exist: bool = False) -> Path:
    """只接受项目 logs/ 直属的 pp_clock_synthetic_*.jsonl 文件。"""
    candidate = Path(path)
    try:
        resolved = candidate.resolve(strict=must_exist)
    except OSError:
        raise ValueError("合成文件路径无效") from None
    if resolved.parent != LOGS_DIR:
        raise ValueError("仅允许项目 logs/ 下的合成文件")
    if (not resolved.name.startswith(SYNTHETIC_PREFIX)
            or resolved.suffix != SYNTHETIC_SUFFIX):
        raise ValueError("仅允许 pp_clock_synthetic_*.jsonl 合成文件")
    if must_exist and not resolved.is_file():
        raise ValueError("合成文件不存在")
    return resolved


def _capture_summary(records, issues, run, expected_samples,
                     compare_units=False):
    # 单位比较只使用读入阶段的问题，不能混入秒制假设特有的公差错误。
    upstream_issues = list(issues)
    summary = analyze(
        records,
        upstream_issues,
        mode="capture",
        expected_samples=expected_samples,
        expected_raw_interval=1.0,
        expected_receive_interval_ns=CAPTURE_RECEIVE_INTERVAL_NS,
        per_tolerance=0.25,
        total_tolerance=1.0,
        per_tolerance_ns=CAPTURE_PER_TOLERANCE_NS,
        total_tolerance_ns=CAPTURE_TOTAL_TOLERANCE_NS,
    )
    summary["run"] = run
    intervals = [
        current["received_ns"] - previous["received_ns"]
        for previous, current in zip(records, records[1:])
    ]
    summary["min_receive_interval_ns"] = min(intervals) if intervals else None
    summary["max_receive_interval_ns"] = max(intervals) if intervals else None
    if compare_units:
        summary["unit_comparison"] = compare_clock_units(
            records, upstream_issues
        )
    return summary


def read_incremental_clock(
    path,
    run: str,
    *,
    clock=time.monotonic_ns,
    sleep=time.sleep,
    timeout_s: float = 40.0,
    poll_s: float = 0.01,
    expected_samples: int = CAPTURE_SAMPLES,
    server_prefix: bool = False,
    compare_units: bool = False,
    path_stat=os.stat,
):
    """逐条读取新出现的完整行，并用读取端自己的时钟记录接收时刻。"""
    if compare_units and expected_samples != CAPTURE_SAMPLES:
        raise ValueError("compare_units requires expected_samples=31")
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("timeout_s 必须是有限正数")
    if not math.isfinite(poll_s) or poll_s < 0:
        raise ValueError("poll_s 必须是有限非负数")
    path = synthetic_file_path(path, must_exist=True)

    records = []
    issues = []
    buffer = b""
    offset = 0
    try:
        stream = open(path, "rb")
    except OSError:
        return _capture_summary(
            records, ["file_open_failed"], run, expected_samples,
            compare_units=compare_units,
        )

    try:
        initial = os.fstat(stream.fileno())
        identity = (initial.st_dev, initial.st_ino)
        deadline_ns = clock() + int(timeout_s * NS_PER_SECOND)

        while True:
            # 截止时间采用“到达即超时”的闭区间边界；读取数据前先检查。
            if clock() >= deadline_ns:
                issues.append("timeout")
                break

            try:
                info = path_stat(path)
            except FileNotFoundError:
                issues.append("file_missing")
                break
            except OSError:
                issues.append("file_stat_failed")
                break

            if (info.st_dev, info.st_ino) != identity:
                issues.append("file_replaced")
                break
            if info.st_size < offset:
                issues.append("file_truncated")
                break

            if info.st_size > offset:
                stream.seek(offset)
                chunk = stream.read(info.st_size - offset)
                if chunk:
                    # 同一批读取到的完整行共享一个接收时刻；跨块行以
                    # 读到终止换行的那一批为准。
                    batch_received_ns = clock()
                    offset += len(chunk)
                    buffer += chunk
                    while b"\n" in buffer:
                        raw_line, buffer = buffer.split(b"\n", 1)
                        line_bytes = raw_line + b"\n"
                        received_ns = batch_received_ns
                        if server_prefix:
                            try:
                                text = line_bytes.decode("utf-8")
                                row = parse_server_line(text)
                            except (UnicodeDecodeError, ValueError):
                                issues.append(SERVER_LOG_ERROR)
                                continue
                        else:
                            text = raw_line.decode(
                                "utf-8", errors="replace"
                            ).rstrip("\r")
                            try:
                                row = parse_line(text)
                            except ValueError:
                                issues.append("invalid_or_truncated_record")
                                continue
                        if row is None or row["run"] != run:
                            continue
                        records.append({
                            "seq": row["seq"],
                            "time_raw": row["time_raw"],
                            "received_ns": received_ns,
                        })

            # 成功前再检查一次，并把最后一次 sleep 限制在剩余时间内。
            now_ns = clock()
            if now_ns >= deadline_ns:
                issues.append("timeout")
                break
            if len(records) >= expected_samples:
                break
            sleep(min(poll_s, (deadline_ns - now_ns) / NS_PER_SECOND))
    finally:
        stream.close()

    if buffer:
        issues.append("tail_truncated_or_incomplete")
    return _capture_summary(
        records, issues, run, expected_samples,
        compare_units=compare_units,
    )


def write_synthetic_clock(
    path,
    run: str,
    *,
    count: int = CAPTURE_SAMPLES,
    interval_s: float = 1.0,
    clock=time.monotonic_ns,
    sleep=time.sleep,
):
    """独立写入端：按单调时钟绝对期限追加并刷新 PP_CLOCK_V1 行。"""
    if count < 1:
        raise ValueError("count 必须为正数")
    if not math.isfinite(interval_s) or interval_s <= 0:
        raise ValueError("interval_s 必须是有限正数")
    path = synthetic_file_path(path)
    if path.exists() and path.stat().st_size != 0:
        raise ValueError("合成文件必须为空")

    interval_ns = int(interval_s * NS_PER_SECOND)
    start_ns = clock()
    with open(path, "a", encoding="utf-8", newline="\n") as stream:
        for seq in range(count):
            deadline_ns = start_ns + seq * interval_ns
            now_ns = clock()
            while now_ns < deadline_ns:
                sleep((deadline_ns - now_ns) / NS_PER_SECOND)
                now_ns = clock()
            payload = json.dumps(
                {"run": run, "seq": seq, "time_raw": seq},
                separators=(",", ":"),
            )
            stream.write(MARKER + payload + "\n")
            stream.flush()
    return {"count": count, "interval_s": interval_s}
