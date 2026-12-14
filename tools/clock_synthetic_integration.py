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
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        summary = read_incremental_clock(
            path, run, timeout_s=40.0, poll_s=0.01,
        )
    finally:
        try:
            writer_stdout, _ = writer.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            writer.kill()
            writer_stdout, _ = writer.communicate()

    result = {
        "samples": summary["samples"],
        "receive_span_ns": summary["receive_span_ns"],
        "min_receive_interval_ns": summary["min_receive_interval_ns"],
        "max_receive_interval_ns": summary["max_receive_interval_ns"],
        "raw_increment": summary["raw_increment"],
        "ratio_raw_per_second": summary["ratio_raw_per_second"],
        "issues": summary["issues"],
        "reliable": summary["reliable"],
        "writer_returncode": writer.returncode,
        "writer_stdout": writer_stdout.strip(),
    }
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    summary_path = path.with_name(path.stem + ".summary.json")
    summary_path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return 0 if summary["reliable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
