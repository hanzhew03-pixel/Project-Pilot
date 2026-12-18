"""Read only published, aggregate report data. Never open experimental logs."""
import json
from math import isclose, isfinite
import re
from statistics import mean

from tools.mailbox import REQUEST

KINDS = {"comparison", "check", "blocked", "training"}
ISSUES = {"none", "timeout", "missing", "mismatch", "crash", "other"}


class Invalid(ValueError):
    """Only fixed, publishable messages should reach the CI summary."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def count(n):
    return type(n) is int and 0 <= n <= 999999999


def load_json(text):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "JSON 字段重复")
        return obj

    try:
        data = json.loads(text, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Invalid("JSON 无效或字段重复") from None
    require(isinstance(data, dict), "需要 JSON 对象")
    return data


def legacy_056(text):
    # Recompute from the published rows. Averages were rounded independently.
    pairs, peaks, means = {}, {}, []
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        row = [s.strip().strip("*") for s in line.strip("|").split("|")]
        if row[0] == "均值":
            means.append(row)
        elif row[0].isdigit():
            i = int(row[0])
            if len(row) == 6:
                key = (i, row[1])
                require(key not in pairs, "056 重复的轨迹行")
                pairs[key] = list(map(float, row[2:]))
            elif len(row) == 7:
                require(i not in peaks, "056 重复的峰高行")
                require(row[2:4] == ["false"]*2 and row[5:] == ["true"]*2, "056 窗口结果异常")
                peaks[i] = [float(row[1]), float(row[4])]
    ids = range(1, 7)
    variants = ("PUBLIC", "candidate")
    require(set(pairs) == {(i, v) for i in ids for v in variants}
            and set(peaks) == set(ids) and len(means) == 3, "056 六跳配对或均值不完整")
    metrics = {}
    for j, variant in enumerate(variants):
        require(means[j][1] == variant, "056 均值标签不符")
        cols = list(zip(*(pairs[i, variant] for i in ids)))
        cols.append([peaks[i][j] for i in ids])
        for k, name in enumerate(("z_mae", "vz_mae", None, None, "apex_equivalent_mae")):
            reported = float(means[j][k+2] if k < 4 else means[2][1+3*j])
            require(isclose(mean(cols[k]), reported, abs_tol=1.01e-6, rel_tol=0),
                    "056 明细与均值不符")
            if name:
                require(min(cols[k]) >= 0, "056 误差不能为负")
                metrics.setdefault(name, []).append(reported)
    require("R-004-79" in text and "指令 94" in text and "10/10" in text
            and "05060ca" in text, "056 任务或测试依据缺失")
    return dict(request="R-004-79", instruction=94, checkpoint=1, revision="05060ca",
                kind="comparison", samples=6, independent=False, tests=[10, 10],
                issue="none", errors=metrics)


def report(number, text):
    require(re.match(rf"^# {number:03d}\b", text), "报告标题与编号不符")
    if number == 56:
        try:
            data = legacy_056(text)
        except (IndexError, ValueError, OverflowError):
            raise Invalid("056 原始表格、任务信息或汇总不一致") from None
    else:
        sections = re.findall(r"^\x60{3}pilot-json[ \t]*\n(.*?)^\x60{3}[ \t]*$", text, re.M | re.S)
        require(len(sections) == 1, "报告需要唯一的 pilot-json 数据块")
        data = load_json(sections[0])
    kind = data.get("kind")
    require(isinstance(kind, str) and kind in KINDS, "报告类型无效")
    keys = {"request", "instruction", "checkpoint", "revision", "kind", "samples",
            "independent", "tests", "issue", "errors"}
    if kind == "training":
        keys.update(("seed", "steps"))
        require(count(data.get("seed")) and count(data.get("steps")) and data["steps"] > 0,
                "训练缺少有效种子或步数")
    require(set(data) == keys, "报告摘要缺字段或含未定义字段")
    require(isinstance(data["request"], str) and re.fullmatch(REQUEST, data["request"])
            and all(count(data[k]) and data[k] > 0 for k in ("instruction", "checkpoint")),
            "报告请求、指令或批次无效")
    require(isinstance(data["revision"], str) and re.fullmatch("[a-f0-9]{7,40}", data["revision"]),
            "缺有效代码版本")
    require(type(data["independent"]) is bool and count(data["samples"])
            and (data["samples"] > 0 or kind in ("blocked", "check")), "样本数或独立性无效")
    tests = data["tests"]
    require(isinstance(tests, list) and len(tests) == 2 and all(map(count, tests))
            and tests[0] <= tests[1], "测试计数无效")
    issue = data["issue"]
    require(isinstance(issue, str) and issue in ISSUES and (kind != "blocked" or issue != "none"),
            "异常标记无效")
    errors = data["errors"]
    require(isinstance(errors, dict) and len(errors) <= 20 and (kind != "comparison" or errors),
            "对照缺少误差指标或指标过多")
    for key, pair in errors.items():
        require(re.fullmatch(r"[a-z][a-z0-9_]{0,39}", key) and isinstance(pair, list)
                and len(pair) == 2 and all(type(x) in (int, float) and 0 <= x <= 1e15
                and isfinite(x) for x in pair), "误差指标必须为成对的非负有限数")
    return data


def comparisons(errors):
    for name, (base, candidate) in errors.items():
        delta = None if not base else (base-candidate)/base*100
        yield dict(metric=name, baseline=base, candidate=candidate,
                   reduction_pct=delta if delta is not None and isfinite(delta) else None,
                   worse=candidate > base)
