"""Read-only project review. No network, input, training or automatic approval."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from tools.mailbox import REQUEST, ROOT, STATUS, INBOX, OUTBOX
from tools.report_check import Invalid, comparisons, count, load_json, report, require

ACK = re.compile(rf"^- ({REQUEST}) 已收到指令 ([1-9]\d*)，来源 ([a-f0-9]{{40}})，", re.M)
STATES = {"active", "waiting", "received", "done", "blocked"}
LEGACY_NO_JSON_REPORTS = frozenset({112, 113, 114, 115, 116, 117})


def read(path):
    require(path.is_file() and not path.is_symlink(), "缺少常规文件")
    return path.read_text(encoding="utf-8-sig")


def mailbox(status, instruction):
    s = load_json(status)
    request = s.get("request")
    require(isinstance(request, str) and re.fullmatch(REQUEST, request)
            and isinstance(s.get("state"), str) and s["state"] in STATES
            and count(s.get("received")) and count(s.get("checkpoint")), "信箱状态格式无效")
    holds = s.get("holds")
    require(isinstance(holds, list) and all(isinstance(h, str) and re.fullmatch(REQUEST, h)
            for h in holds) and len(holds) == len(set(holds)), "暂停列表无效")
    header, _, body = instruction.partition("\n")
    match = re.fullmatch(rf"# ([1-9][0-9]{{0,8}}) ({REQUEST})", header)
    require(match and body.strip(), "指令缺标题或正文")
    seq, owner = match.groups()
    pending = int(seq) - s["received"]
    require(pending in (0, 1) and (owner == request or (s["state"] == "waiting" and not pending)),
            "指令与状态不匹配或序号跳跃")
    require(not pending or s["state"] in ("active", "waiting"), "该状态仍有未领指令")
    return dict(s, pending=bool(pending))


def transition(old, old_body, new, new_body):
    require(new["received"] >= old["received"], "回执序号倒退")
    if old["pending"] and new["received"] == old["received"]:
        require(old_body == new_body, "未领取指令被覆盖")
    if old["request"] == new["request"]:
        require(new["checkpoint"] >= old["checkpoint"], "同一任务批次倒退")
    elif new["received"] == old["received"]:
        require(old["state"] in ("blocked", "done"), "未结束即切换请求")
    if new["received"] == old["received"] and not new["pending"]:
        require(old_body == new_body, "已领取指令被原序号改写")
    return sorted(set(old["holds"]) - set(new["holds"]))


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                          timeout=10).stdout.decode("utf-8").replace("\r\n", "\n")


def prior(root, ref):
    require(re.fullmatch("[0-9a-f]{40}|HEAD", ref), "无效的核对版本")
    body = git(root, "show", f"{ref}:{INBOX}")
    return mailbox(git(root, "show", f"{ref}:{STATUS}"), body), body


def catalog(root):
    found = {}
    for path in sorted((root / "reports").glob("*.md")):
        match = re.match(r"^(\d+)", path.name)
        if not match:
            continue
        num = int(match[1])
        if num < 56:
            continue
        require(re.fullmatch(rf"{num:03d}_[a-zA-Z0-9_-]+\.md", path.name), "报告文件名不规范")
        require(num not in found, "报告编号重复")
        try:
            found[num] = report(num, read(path))
        except Invalid as exc:
            raise Invalid(f"报告 {num:03d} · {exc}") from None
    require(56 in found and len(found) == max(found)-55, "报告从 056 起缺号")
    return found


def catalog_with_legacy(root):
    found = {}
    legacy_nums = []
    seen = set()
    for path in sorted((root / "reports").glob("*.md")):
        match = re.match(r"^(\d+)", path.name)
        if not match:
            continue
        num = int(match[1])
        if num < 56:
            continue
        require(re.fullmatch(rf"{num:03d}_[a-zA-Z0-9_-]+\.md", path.name), "报告文件名不规范")
        require(num not in seen, "报告编号重复")
        seen.add(num)
        text = read(path)
        has_pilot_json = re.search(r"^\x60{3}pilot-json[ \t]*\n(.*?)^\x60{3}[ \t]*$", text, re.M | re.S)
        if num in LEGACY_NO_JSON_REPORTS and not has_pilot_json:
            if not re.match(rf"^# {num:03d}\b", text):
                raise Invalid(f"报告 {num:03d} · 报告标题与编号不符")
            legacy_nums.append(num)
            continue
        try:
            found[num] = report(num, text)
        except Invalid as exc:
            raise Invalid(f"报告 {num:03d} · {exc}") from None
    require(56 in seen and len(seen) == max(seen)-55, "报告从 056 起缺号")
    return found, legacy_nums


def inspect(root=ROOT, base="HEAD"):
    s, body = read(root / STATUS), read(root / INBOX)
    state = mailbox(s, body)
    warnings = []
    if (root / "communication/STOP.md").exists() or (root / "communication/STOP.md").is_symlink():
        raise Invalid("存在 STOP.md，停止执行并人工核实")
    request, seq, cp = state["request"], state["received"], state["checkpoint"]
    outbox = read(root / OUTBOX)
    receipts = ACK.findall(outbox)
    numbers = [int(n) for _, n, _ in receipts]
    require(numbers == sorted(set(numbers)) and (numbers[-1] if numbers else 0) == seq,
            "回执缺失、重复或乱序")
    if seq and not state["pending"] and state["state"] != "waiting":
        require(receipts[-1][0] == request, "当前回执请求不符")
    if base:
        old, before = prior(root, base)
        removed = transition(old, before, state, body)
        if removed:
            warnings.append("暂停项有移除，请核实用户授权")
        if seq > old["received"]:
            require(len(numbers) >= seq-old["received"] and
                    numbers[-(seq-old["received"])] == old["received"]+1,
                    "本次更新缺少连续回执")
            for owner, n, source in receipts[-(seq-old["received"]):]:
                prior_state, prior_body = prior(root, source)
                require(prior_state["pending"] and prior_state["request"] == owner and
                        prior_state["received"]+1 == int(n), "回执来源不是对应的待领指令")
                if old["pending"] and int(n) == old["received"]+1:
                    require(prior_body == before, "被领取的指令与先前待领正文不同")
                if int(n) == seq and not state["pending"]:
                    require(body == prior_body, "领取时指令正文变化")
    if state["state"] == "blocked":
        warnings.append("请求受阻，请检查停止原因")
    if state["pending"]:
        warnings.append("有待领取指令，勿覆盖或重复派发")
    reports, legacy_nums = catalog_with_legacy(root)
    if legacy_nums:
        warnings.append("历史报告 " + ",".join(f"{n:03d}" for n in sorted(legacy_nums)) + " 无 pilot-json（显式豁免，未补造数据）")
    number = max(reports)
    latest = reports[number]
    require(latest["instruction"] <= seq, "报告引用了尚未领取的指令")
    if latest["request"] != request:
        require(latest["instruction"] < seq or state["pending"] or state["state"] == "waiting",
                "最新报告的请求与指令归属不符")
    if cp:
        matches = re.findall(rf"^- {re.escape(request)} checkpoint (\d+)\b.*$", outbox, re.M)
        require(len(matches) == cp and all(int(n) == i for i, n in enumerate(matches, 1)), "批次缺失、重复或与状态不符")
        block = outbox.rsplit(f"- {request} checkpoint {cp}", 1)[-1].split("\n- ", 1)[0]
        if latest["request"] == request:
            require(latest["checkpoint"] == cp and
                    re.search(rf"(?:报告\s*|reports/){number:03d}(?!\d)", block),
                    "最新报告与信箱批次不匹配")
            if state["state"] == "done":
                require(latest["instruction"] == seq, "末次指令缺少报告")
        elif state["state"] == "done":
            raise Invalid("已完成请求缺少报告")
        else:
            warnings.append("当前批次未关联报告，请核对反馈")
    elif state["state"] == "done" or latest["request"] == request:
        raise Invalid("完成状态或报告缺少批次")
    if base:
        for n, item in reports.items():
            if n >= 57:
                git(root, "rev-parse", "--verify", item["revision"]+"^{commit}")
    if latest["request"] != request or latest["instruction"] != seq or state["pending"]:
        warnings.append("下列指标来自上一批，不能作为新指令的结果")
    if latest["kind"] == "blocked" and state["state"] == "done" and latest["request"] == request:
        raise Invalid("阻塞报告与完成状态冲突")
    if latest["issue"] != "none":
        warnings.append("报告标记了运行异常")
    if latest["tests"][0] != latest["tests"][1] or not latest["tests"][1]:
        warnings.append("报告测试未全部通过或未运行")
    if not latest["independent"]:
        warnings.append("缺独立验证，只作诊断")
    rows = list(comparisons(latest["errors"]))
    for row in rows:
        if row["worse"]:
            warnings.append("误差增大 · " + row["metric"])
    output = dict(status={k: state[k] for k in ("request", "state", "received", "pending", "checkpoint", "holds")},
                  report=number, details=latest, comparisons=rows, warnings=warnings)
    if base:
        old_reports = git(root, "ls-tree", "--name-only", base, "--", "reports/").splitlines()
        require(not any(re.match(r"reports/[0-9]{3,}_", name) and not (root / name).is_file()
                        for name in old_reports), "已有编号报告被移除或改名")
        reviewed = re.findall(r"已审至 ([a-f0-9]{40})", read(root / "communication/REVIEW.md"))
        require(reviewed, "缺少已审提交")
        output["reviewed"] = reviewed[-1]
        if git(root, "diff", "--name-only", reviewed[-1], "--", "reports/").strip():
            warnings.append("存在变更报告，需人工增量审核")
    return output


def render(data):
    s, d = data["status"], data["details"]
    holds = "、".join(s["holds"]) or "无"
    pending = f"待领 {s['received']+1}" if s["pending"] else "无待领指令"
    result = [f"## Project Pilot · {s['request']} · {s['state']}",
              f"已领 {s['received']} · {pending} · 批次 {s['checkpoint']} · 暂停 {holds}",
              f"\n报告 {data['report']:03d} · {d['request']} · 指令 {d['instruction']} · "
              f"版本 {d['revision']} · 样本 {d['samples']} · 报告内测试 {d['tests'][0]}/{d['tests'][1]}",
              f"\n类型 {d['kind']} · 异常标记 {d['issue']} · 独立验证声明 {'有' if d['independent'] else '无'}"]
    if "reviewed" in data:
        result.append(f"\n上次审核位置 `{data['reviewed'][:12]}`")
    if data["report"] == 56:
        result.append("\n单跳 · 750/340 对比 600/298 · 同局前六跳 · 起落窗口命中 0/6 → 6/6")
    if data["comparisons"]:
        result.extend(["", "| 误差 | 基线 | 候选 | 降低比例 |", "|---|---:|---:|---:|"])
        for row in data["comparisons"]:
            pct = row["reduction_pct"]
            label = "不可计算" if pct is None else f"{pct:.2f}%"
            label_zh = {"z_mae": "高度", "vz_mae": "竖直速度", "apex_equivalent_mae": "等效峰高"}.get(row["metric"], "")
            result.append(f"| {label_zh} `{row['metric']}` | {row['baseline']} | {row['candidate']} | {label} |")
    result.append("\n### 人工复核")
    result.extend("- " + w for w in data["warnings"])
    result.append("- 仅核对通信和报告数据。通过检查不代表模型验收或操作授权。")
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="HEAD")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        data = inspect(base=args.base)
    except (Invalid, OSError, UnicodeError, subprocess.SubprocessError) as exc:
        message = str(exc) if isinstance(exc, Invalid) else "文件或 Git 版本读取失败，请检查本地历史"
        print(json.dumps({"error": message}, ensure_ascii=False) if args.json else "## 检查失败 · " + message)
        return 1
    print(json.dumps(data, ensure_ascii=False, allow_nan=False) if args.json else render(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
