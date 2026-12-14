"""Windows 侧一次约 30 秒的合成增量联调（不属于常规单元测试）。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.clock_incremental import (
    LOGS_DIR,
    SYNTHETIC_PREFIX,
    read_incremental_clock,
)


def wait_for_writer(writer, timeout: float = 10.0):
    """返回 (是否等待超时, 退出码)；等待超时会终止并回收写入进程。"""
    try:
        writer.communicate(timeout=timeout)
        return False, writer.returncode
    except subprocess.TimeoutExpired:
        writer.kill()
        writer.communicate()
        return True, writer.returncode


def merge_writer_result(summary, writer_returncode, writer_wait_timeout):
    """把读取结果和写入进程结果合并成同一份控制台/摘要结果。"""
    issues = list(summary.get("issues", []))
    if writer_wait_timeout:
        issues.append("writer_wait_timeout")
    elif writer_returncode != 0:
        issues.append("writer_failed")
    issues = sorted(set(issues))
    reliable = (
        bool(summary.get("reliable"))
        and not writer_wait_timeout
        and writer_returncode == 0
    )
    return {
        "samples": summary.get("samples"),
        "receive_span_ns": summary.get("receive_span_ns"),
        "min_receive_interval_ns": summary.get("min_receive_interval_ns"),
        "max_receive_interval_ns": summary.get("max_receive_interval_ns"),
        "raw_increment": summary.get("raw_increment"),
        "ratio_raw_per_second": summary.get("ratio_raw_per_second"),
        "issues": issues,
        "reliable": reliable,
        "writer_returncode": writer_returncode,
        "writer_wait_timeout": writer_wait_timeout,
    }


def main():
    run = "synthetic30"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = LOGS_DIR / (
        f"{SYNTHETIC_PREFIX}{stamp}_{os.getpid()}.jsonl"
    )
    with open(path, "x", encoding="utf-8"):
        pass

    writer = subprocess.Popen(
        [
            sys.executable, "-m", "tools.clock_synthetic_writer",
            str(path), "--run", run,
        ],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        summary = read_incremental_clock(
            path, run, timeout_s=40.0, poll_s=0.01,
        )
    finally:
        writer_wait_timeout, writer_returncode = wait_for_writer(writer)

    result = merge_writer_result(
        summary, writer_returncode, writer_wait_timeout
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    summary_path = path.with_name(path.stem + ".summary.json")
    summary_path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return 0 if result["reliable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
