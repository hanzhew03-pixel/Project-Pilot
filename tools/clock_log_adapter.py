"""严格剥离已知服务端日志前缀后复用 PP_CLOCK_V1 解析器。"""
import re

from tools.check_clock import MARKER, parse_line

ERROR_MESSAGE = "invalid PP_CLOCK_V1 server log line"

PREFIX_PATTERN = re.compile(
    r"^\[[0-9]{4}-[0-9]{2}-[0-9]{2}\] "
    r"\[[0-9]{2}:[0-9]{2}:[0-9]{2}\] "
    r"\[SCRIPT SV\] \[info\] "
)
OTHER_VERSION_PATTERN = re.compile(r"^PP_CLOCK_V1[0-9]+ ")


def _split_line_ending(line: str):
    if line.endswith("\r\n"):
        return line[:-2], True
    if line.endswith("\n"):
        return line[:-1], True
    return line, False


def parse_server_line(line: str):
    """只解析已知服务端日志前缀后的完整 PP_CLOCK_V1 行。"""
    if not isinstance(line, str):
        raise ValueError(ERROR_MESSAGE)

    body, has_line_ending = _split_line_ending(line)
    match = PREFIX_PATTERN.match(body)
    if match is None:
        return None

    remainder = body[match.end():]
    if OTHER_VERSION_PATTERN.match(remainder):
        return None
    if not remainder.startswith(MARKER):
        if remainder.startswith("PP_CLOCK_V1"):
            # 截断或缺少 V1 分隔符。
            raise ValueError(ERROR_MESSAGE)
        return None

    # 从这里开始视为已识别的 V1 诊断行；任何截断/嵌套/负载问题都统一报错。
    if not has_line_ending:
        raise ValueError(ERROR_MESSAGE)
    if "\n" in body or "\r" in body:
        raise ValueError(ERROR_MESSAGE)

    try:
        return parse_line(remainder)
    except (ValueError, RecursionError):
        raise ValueError(ERROR_MESSAGE) from None
