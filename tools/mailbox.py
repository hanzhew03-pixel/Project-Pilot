"""GitHub 单槽信箱。只读远端，显式 ack 仅生成本地回执。"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
BOX = "communication/"
STATUS = BOX + "STATUS.json"
INBOX = BOX + "TO_DEEPSEEK.md"
OUTBOX = BOX + "TO_CODEX.md"
REQUEST = r"[A-Z][A-Z0-9-]{0,47}"
DELAYS = range(120, 1801, 120)


class Stop(Exception):
    pass


def git(*args, timeout=10, root=None):
    return subprocess.run(
        ["git", *args], cwd=ROOT if root is None else root,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=True, timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
    ).stdout.decode("utf-8")


def read(commit, path, root=None):
    return git("show", f"{commit}:{path}", root=root)


def inspect(request, cache=None):
    git("fetch", "--quiet", "--no-tags", "origin",
        "refs/heads/main:refs/remotes/origin/main", timeout=20)
    tip = git("rev-parse", "refs/remotes/origin/main").strip()
    status = json.loads(read(tip, STATUS))
    if not isinstance(status, dict) or type(status.get("received")) is not int:
        raise Stop("状态格式错误")
    if status.get("request") != request:
        raise Stop("请求已切换，停止旧轮询")
    if status.get("state") == "active":
        if git("ls-tree", "--name-only", tip, "--", BOX + "STOP.md").strip():
            raise Stop("Codex 紧急暂停，先安全收尾并核对远端 communication/STOP.md")
    elif status.get("state") != "waiting":
        raise Stop("当前请求不在等待中，请检查已有回执")
    # 回复只改正文，不能仅凭 STATUS 未变就跳过新指令。
    if cache is not None:
        key = (request, status["received"], git("rev-parse", f"{tip}:{INBOX}").strip())
        if cache.get("seen") == key:
            return None
    body = read(tip, INBOX)
    header, _, message = body.partition("\n")
    match = re.fullmatch(r"# ([1-9][0-9]{0,8}) (" + REQUEST + ")", header)
    if not match or not message.strip():
        raise Stop("指令为空或格式错误")
    seq = int(match[1])
    if seq <= status["received"]:
        if cache is not None:
            cache["seen"] = key
        return None
    if match[2] != request or seq != status["received"] + 1:
        raise Stop("指令与请求不匹配或编号跳跃")
    return tip, status, body


def poll(request, once=False):
    start = time.monotonic()
    failures = 0
    cache = {}
    if not once:
        print(f"已开始等待，每 {DELAYS.step // 60} 分钟检查一次，最多 {len(DELAYS)} 次。", flush=True)
    for index, offset in enumerate([0] if once else DELAYS, 1):
        time.sleep(max(0, start + offset - time.monotonic()))
        if not once:
            print(f"第 {offset // 60} 分钟，检查信箱 {index}/{len(DELAYS)}", flush=True)
        try:
            result = inspect(request) if once else inspect(request, cache)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            failures += 1
            print("本次 Git 查询失败。", flush=True)
            continue
        if result:
            tip, _, body = result
            print(f"待核验 {tip}\n{body}")
            return 0
    if failures:
        print(f"有 {failures} 次 Git 检查失败，请检查连接与认证。")
        return 2
    print("未收到新指令，停止等待。")
    return 1


def acknowledge(request, expected):
    result = inspect(request)
    if not result or result[0] != expected:
        raise Stop("没有新指令或远端已变化，请重新检查")
    tip, status, _ = result
    if git("rev-parse", "HEAD").strip() != tip or git(
            "status", "--porcelain", "--", BOX):
        raise Stop("先同步到目标提交，并保留信箱内未提交的修改")
    seq = status["received"] + 1
    status["received"] = seq
    if status["state"] == "waiting":
        status["state"] = "received"
    # 独占创建，避免两个本机等待者同时登记。中断时保留记录供核对。
    folder = ROOT / ".pilot-local" / "receipts"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{seq}.txt").open("x", encoding="utf-8") as receipt:
        receipt.write(f"{request} {tip}\n")
    with (ROOT / OUTBOX).open("a", encoding="utf-8") as out:
        out.write(f"\n- {request} 已收到指令 {seq}，来源 {tip}，尚未执行。\n")
    (ROOT / STATUS).write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print("本地回执已生成。核对并推送回执，验证远端后再执行。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "wait", "ack"])
    parser.add_argument("request")
    parser.add_argument("commit", nargs="?")
    args = parser.parse_args()
    if not re.fullmatch(REQUEST, args.request):
        parser.error("无效请求编号")
    try:
        if args.action == "ack":
            if not re.fullmatch("[0-9a-f]{40}", args.commit or ""):
                parser.error("ack 需要检查时返回的完整提交号")
            return acknowledge(args.request, args.commit)
        if args.action == "wait" and json.loads((ROOT / STATUS).read_text(encoding="utf-8")).get("state") == "active":
            raise Stop("连续执行期间只用 check，不阻塞等待")
        return poll(args.request, args.action == "check")
    except Stop as exc:
        print(exc)
    except FileExistsError:
        print("已有本地回执，请核对，禁止重复执行。")
    except (OSError, ValueError, subprocess.SubprocessError):
        print("读写或 Git 操作异常，暂停并核对状态。")
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
