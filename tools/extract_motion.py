"""离线提取并检查带批次/分段封套的动作观测 v2 原始记录。

只读取本机文本；错误只带行号和固定说明，不回显原始内容、会话或批次。
提取出的每段 v2 行复用 tools.check_motion.check_motion 校验。
"""
import json
import sys

from tools.check_motion import CHANNELS, check_motion
from tools.check_observations import unique

RAW_PREFIX = "PP_MOTION_V2 "
RAW_PREFIX_BODY = "PP_MOTION_V2"

KEYS = {
    "batch_start": {"kind", "batch", "run_id", "source", "map"},
    "segment_start": {"kind", "batch", "run_id", "session", "segment", "channels"},
    "frame": {"kind", "batch", "run_id", "session", "segment", "row"},
    "segment_end": {"kind", "batch", "run_id", "session", "segment", "count", "last_seq", "reason"},
    "batch_end": {"kind", "batch", "run_id", "segments", "reason"},
}
SEGMENT_REASONS = {"stop", "timeout", "rollover", "map_changed", "player_changed", "respawn"}
BATCH_REASONS = {"stop", "timeout", "map_changed", "player_changed", "respawn"}
BAD_REASONS = {"event_overflow", "event_loss"}


def _fail(line_no, message):
    raise ValueError(f"第 {line_no} 行：{message}")


def _parse(line_no, payload):
    try:
        obj = json.loads(payload, object_pairs_hook=unique)
    except (ValueError, TypeError, OverflowError, RecursionError):
        _fail(line_no, "原始记录格式无效")
    if not isinstance(obj, dict):
        _fail(line_no, "原始记录格式无效")
    kind = obj.get("kind")
    if not isinstance(kind, str) or kind not in KEYS or set(obj) != KEYS[kind]:
        _fail(line_no, "原始记录封套字段无效")
    # Python 中 True == 1，段号必须在比较前严格检查类型。
    if "segment" in obj and type(obj["segment"]) is not int:
        _fail(line_no, "段号类型无效")
    if "reason" in obj and not isinstance(obj["reason"], str):
        _fail(line_no, "结束原因无效")
    return obj


def _nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def _channel_set(value, line_no):
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        _fail(line_no, "通道字段无效")
    if len(value) != len(set(value)) or not set(value) <= CHANNELS:
        _fail(line_no, "不支持的通道或通道重复")
    return set(value)


def _validate_row(line_no, row, run_id, current):
    if not isinstance(row, dict):
        _fail(line_no, "动作字段无效")
    if (row.get("run_id") != run_id or row.get("session") != current["session"]
            or row.get("source") != "server" or row.get("map") != "mp_angel_city"):
        _fail(line_no, "混入其他运行、端或段")
    if type(row.get("seq")) is not int or row["seq"] != len(current["lines"]):
        _fail(line_no, "序号缺失、重复或乱序")
    if _channel_set(row.get("channels"), line_no) != current["channels"]:
        _fail(line_no, "段内通道不一致")
    try:
        return json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (ValueError, TypeError, OverflowError, RecursionError):
        _fail(line_no, "动作字段无效")


def _extract(lines, expected_batch):
    if not _nonempty_text(expected_batch):
        raise ValueError("预期批次无效")

    started = False
    ended = False
    run_id = None
    current = None
    segments = []
    sessions = set()
    last_reason = None
    boundary = None
    line_count = 0

    for raw in lines:
        line_count += 1
        if not isinstance(raw, str):
            _fail(line_count, "原始记录格式无效")
        text = raw.rstrip("\r\n")
        pos = text.find(RAW_PREFIX_BODY)
        if pos < 0:
            continue
        if not text.startswith(RAW_PREFIX, pos):
            _fail(line_count, "动作记录前缀残缺或分隔符无效")
        if ended:
            _fail(line_count, "批次结束后仍有记录")
        payload = text[pos + len(RAW_PREFIX):]
        obj = _parse(line_count, payload)
        kind = obj["kind"]

        if obj["batch"] != expected_batch or not _nonempty_text(obj["batch"]):
            _fail(line_count, "批次不匹配")

        if kind == "batch_start":
            if started:
                _fail(line_count, "批次起始标记重复")
            if (not _nonempty_text(obj["run_id"]) or obj["source"] != "server"
                    or obj["map"] != "mp_angel_city"):
                _fail(line_count, "批次起始内容无效")
            if expected_batch.startswith("m2b_") and obj["run_id"] != "m2r_" + expected_batch[4:]:
                _fail(line_count, "运行标识与独立批次不匹配")
            started = True
            run_id = obj["run_id"]
            continue

        if not started:
            _fail(line_count, "缺少批次起始标记")
        if obj["run_id"] != run_id:
            _fail(line_count, "混入其他运行或段")

        if kind == "segment_start":
            if current is not None:
                _fail(line_count, "前一段尚未结束")
            if segments and last_reason != "rollover":
                _fail(line_count, "终止后不能开启新段")
            if not _nonempty_text(obj["session"]) or obj["session"] in sessions:
                _fail(line_count, "段起始内容无效")
            if obj["segment"] != len(segments) + 1:
                _fail(line_count, "分段标识不连续")
            sessions.add(obj["session"])
            channels = _channel_set(obj["channels"], line_count)
            current = {
                "index": obj["segment"],
                "session": obj["session"],
                "channels": channels,
                "lines": [],
            }
            continue

        if kind == "frame":
            if current is None:
                _fail(line_count, "数据段尚未开始")
            if obj["session"] != current["session"] or obj["segment"] != current["index"]:
                _fail(line_count, "混入其他运行、端或段")
            row = obj["row"]
            encoded = _validate_row(line_count, row, run_id, current)
            # 采集端在同一 now 上先关闭旧段，再写新段的无事件首帧。
            if not current["lines"] and segments and row.get("time_s") != boundary:
                _fail(line_count, "换段时钟不连续")
            current["lines"].append(encoded)
            boundary = row.get("time_s")

        elif kind == "segment_end":
            if current is None:
                _fail(line_count, "数据段尚未开始")
            if obj["session"] != current["session"] or obj["segment"] != current["index"]:
                _fail(line_count, "混入其他运行、端或段")
            reason = obj["reason"]
            if reason in BAD_REASONS:
                _fail(line_count, "数据段因丢失或溢出未完整")
            if reason not in SEGMENT_REASONS:
                _fail(line_count, "数据段结束原因无效")
            if (type(obj["count"]) is not int or type(obj["last_seq"]) is not int
                    or obj["count"] != len(current["lines"])
                    or obj["last_seq"] != len(current["lines"]) - 1):
                _fail(line_count, "段计数或末序号不一致")
            try:
                summary = check_motion(current["lines"])
            except ValueError:
                _fail(line_count, "动作字段、批次或时序无效")
            last_reason = reason
            segments.append({
                "index": current["index"],
                "lines": current["lines"],
                "summary": summary,
            })
            current = None

        elif kind == "batch_end":
            if current is not None:
                _fail(line_count, "数据段尚未结束")
            reason = obj["reason"]
            if reason in BAD_REASONS:
                _fail(line_count, "批次因丢失或溢出未完整")
            if reason not in BATCH_REASONS:
                _fail(line_count, "批次结束原因无效")
            if type(obj["segments"]) is not int or obj["segments"] != len(segments):
                _fail(line_count, "批次数段计数不一致")
            if not segments:
                _fail(line_count, "缺少数据段")
            if reason != last_reason:
                _fail(line_count, "批次与末段结束原因不一致")
            ended = True

    if not started:
        _fail(max(1, line_count), "缺少批次起始标记")
    if current is not None:
        _fail(max(1, line_count), "数据段缺少结束标记")
    if not ended:
        _fail(max(1, line_count), "批次缺少结束标记")
    return segments


def extract_motion(lines, expected_batch):
    """提取每段 v2 JSON 行列表；严格拒绝缺尾、截断、丢号、混段或混批次。"""
    return [segment["lines"] for segment in _extract(lines, expected_batch)]


def summarize_motion(lines, expected_batch):
    """返回不含批次、运行、会话和原始内容的逐段 check_motion 摘要。"""
    segments = _extract(lines, expected_batch)
    return {
        "segments": len(segments),
        "checks": [segment["summary"] for segment in segments],
    }


def main():
    if len(sys.argv) != 3:
        print("用法：python -m tools.extract_motion <原始记录> <预期批次>")
        return 2
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as stream:
            result = summarize_motion(stream, sys.argv[2])
    except (OSError, UnicodeError):
        print("无法读取 UTF-8 原始记录", file=sys.stderr)
        return 2
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
