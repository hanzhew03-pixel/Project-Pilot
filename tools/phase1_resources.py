"""只读采样 Windows 游戏进程，不保存日志，也不推断进程角色。"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

# 只取候选进程的计数器，避免读取命令行、窗口名或账号信息。
QUERY = r"""
$ErrorActionPreference = 'Stop'
$rows = @(Get-Process | Where-Object {
    $_.ProcessName -in @('Titanfall2','NorthstarLauncher','Northstar')
} | ForEach-Object {
    $start = $_.StartTime
    $cpu = $_.TotalProcessorTime
    if ($null -eq $start -or $null -eq $cpu) { throw 'Counters unavailable' }
    [pscustomobject]@{
        pid = $_.Id
        start = $start.ToUniversalTime().Ticks
        cpu = $cpu.Ticks
        memory = $_.WorkingSet64
        tick = [Diagnostics.Stopwatch]::GetTimestamp()
    }
})
ConvertTo-Json -Compress -InputObject @{
    rows = $rows
    frequency = [Diagnostics.Stopwatch]::Frequency
    cores = [Environment]::ProcessorCount
}
"""


def snapshot():
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", QUERY],
        capture_output=True, timeout=15, check=True,
    )
    return json.loads(result.stdout)


def summarize(samples):
    """按 PID 和启动时间分组，CPU 为区间累计用时占全部逻辑核容量的比例。"""
    groups = {}
    for sample in samples:
        for row in sample["rows"]:
            key = row["pid"], row["start"]
            groups.setdefault(key, []).append(row)

    lines = []
    for (pid, _), rows in groups.items():
        first, last = rows[0], rows[-1]
        elapsed = (last["tick"] - first["tick"]) / samples[0]["frequency"]
        used = (last["cpu"] - first["cpu"]) / 10_000_000
        peak = max(row["memory"] for row in rows) / 2**20
        cpu = "未验证"
        if elapsed > 0 and used >= 0:
            cpu = f'{100 * used / elapsed / samples[0]["cores"]:.2f}%'
        lines.append(
            f"PID {pid} | {len(rows)}/{len(samples)} 次 | 间隔 {elapsed:.2f} s"
            f" | 平均 CPU {cpu} | 采样工作集峰值 {peak:.1f} MiB"
        )
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30, choices=range(1, 121),
                        metavar="1-120", help="采样时长，默认 30 秒")
    args = parser.parse_args()
    if os.name != "nt":
        print("仅支持 Windows，未采样。")
        return 2
    try:
        samples = [snapshot()]
        start = time.monotonic()
        for offset in range(2, args.seconds + 2, 2):
            target = start + min(offset, args.seconds)
            time.sleep(max(0, target - time.monotonic()))
            samples.append(snapshot())
            if time.monotonic() - start >= args.seconds:
                break
        lines = summarize(samples)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            ZeroDivisionError):
        print("无法读取计数器，本轮未验证。")
        return 2
    if not lines:
        print("未检测到候选进程，本轮未验证。")
        return 1
    print(*lines, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
