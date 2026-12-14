import json
import unittest
from unittest.mock import patch

from tools.check_clock import MARKER, parse_line
from tools.clock_log_adapter import ERROR_MESSAGE, parse_server_line

PREFIX = "[2000-01-02] [03:04:05] [SCRIPT SV] [info] "
PAYLOAD = '{"run":"synthetic","seq":3,"time_raw":1.25}'


def server_line(payload=PAYLOAD, prefix=PREFIX, ending="\n"):
    return prefix + MARKER + payload + ending


def split_complete_lines(chunks):
    """测试用分块器：保留原始行尾，返回完整行字节与残行。"""
    buffer = b""
    lines = []
    for chunk in chunks:
        buffer += chunk
        while b"\n" in buffer:
            raw, buffer = buffer.split(b"\n", 1)
            lines.append((raw + b"\n").decode("utf-8"))
    return lines, buffer


class ClockLogAdapterTests(unittest.TestCase):
    def test_lf_valid_matches_original_parser(self):
        line = server_line()
        self.assertEqual(parse_server_line(line), parse_line(MARKER + PAYLOAD))

    def test_crlf_valid_matches_original_parser(self):
        line = server_line(ending="\r\n")
        self.assertEqual(parse_server_line(line), parse_line(MARKER + PAYLOAD))

    def test_wrong_channel_or_level_is_unrelated(self):
        for prefix in (
            "[2000-01-02] [03:04:05] [SCRIPT CL] [info] ",
            "[2000-01-02] [03:04:05] [SCRIPT SV] [warn] ",
            "[2000-01-02] [03:04:05] [SCRIPT SV] [INFO] ",
        ):
            self.assertIsNone(parse_server_line(server_line(prefix=prefix)))

    def test_wrong_timestamp_shape_is_unrelated(self):
        for prefix in (
            "[2000-1-2] [03:04:05] [SCRIPT SV] [info] ",
            "[2000-01-02] [3:04:05] [SCRIPT SV] [info] ",
            "[2000-01-02] [03:04:05] [SCRIPT SV] [info]  ",
        ):
            self.assertIsNone(parse_server_line(server_line(prefix=prefix)))

    def test_non_ascii_timestamp_digits_are_unrelated(self):
        prefix = "[٢٠٠٠-٠١-٠٢] [03:04:05] [SCRIPT SV] [info] "
        self.assertIsNone(parse_server_line(server_line(prefix=prefix)))

    def test_other_numeric_versions_are_unrelated(self):
        for version in ("PP_CLOCK_V10 hello", "PP_CLOCK_V11 hello",
                        "PP_CLOCK_V123 hello"):
            self.assertIsNone(parse_server_line(PREFIX + version + "\n"))

    def test_v1_missing_separator_still_raises(self):
        for remainder in (
            "PP_CLOCK_V1" + PAYLOAD,
            "PP_CLOCK_V1" + "X" + PAYLOAD,
        ):
            with self.assertRaises(ValueError) as context:
                parse_server_line(PREFIX + remainder + "\n")
            self.assertEqual(str(context.exception), ERROR_MESSAGE)

    def test_recursion_error_is_converted_to_fixed_error(self):
        with patch(
            "tools.clock_log_adapter.parse_line",
            side_effect=RecursionError("synthetic"),
        ):
            with self.assertRaises(ValueError) as context:
                parse_server_line(server_line())
        self.assertEqual(str(context.exception), ERROR_MESSAGE)

    def test_unrelated_exception_is_not_swallowed(self):
        with patch(
            "tools.clock_log_adapter.parse_line",
            side_effect=KeyError("synthetic"),
        ):
            with self.assertRaises(KeyError):
                parse_server_line(server_line())

    def test_chunked_crlf_preserves_line_ending(self):
        line = server_line(ending="\r\n").encode("utf-8")
        lines, residual = split_complete_lines([line[:-1], line[-1:]])
        self.assertEqual(residual, b"")
        self.assertEqual(len(lines), 1)
        self.assertEqual(parse_server_line(lines[0]), parse_line(MARKER + PAYLOAD))

    def test_chunked_utf8_splits_inside_code_point(self):
        payload = json.dumps(
            {"run": "合成批次", "seq": 0, "time_raw": 1.5},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        line = server_line(payload).encode("utf-8")
        split_at = line.index("合".encode("utf-8")) + 1
        lines, residual = split_complete_lines(
            [line[:split_at], line[split_at:]]
        )
        self.assertEqual(residual, b"")
        self.assertEqual(len(lines), 1)
        self.assertEqual(parse_server_line(lines[0])["run"], "合成批次")

    def test_chunked_multiple_lines(self):
        first = server_line('{"run":"a","seq":0,"time_raw":1}')
        second = server_line('{"run":"b","seq":0,"time_raw":2}')
        lines, residual = split_complete_lines([(first + second).encode("utf-8")])
        self.assertEqual(residual, b"")
        self.assertEqual([parse_server_line(line)["run"] for line in lines],
                         ["a", "b"])

    def test_chunked_trailing_partial_is_not_a_success(self):
        complete = server_line().encode("utf-8")
        partial = (PREFIX + MARKER + '{"run":"partial",').encode("utf-8")
        lines, residual = split_complete_lines([complete + partial])
        self.assertEqual(len(lines), 1)
        self.assertNotEqual(residual, b"")
        self.assertEqual(parse_server_line(lines[0]), parse_line(MARKER + PAYLOAD))

    def test_unrelated_and_marker_elsewhere_are_none(self):
        self.assertIsNone(parse_server_line("noise\n"))
        self.assertIsNone(parse_server_line(""))
        self.assertIsNone(parse_server_line("no newline"))
        self.assertIsNone(parse_server_line(PREFIX + "message " + MARKER + PAYLOAD + "\n"))

    def test_marker_text_inside_payload_is_not_used(self):
        payload = '{"run":"PP_CLOCK_V1 nested","seq":0,"time_raw":1}'
        line = server_line(payload)
        self.assertEqual(parse_server_line(line), parse_line(MARKER + payload))

    def test_truncated_or_missing_newline_raises(self):
        for line in (
            server_line(ending=""),
            PREFIX + MARKER.rstrip() + PAYLOAD,
            PREFIX + "PP_CLOCK_V1" + PAYLOAD + "\n",
        ):
            with self.assertRaises(ValueError) as context:
                parse_server_line(line)
            self.assertEqual(str(context.exception), ERROR_MESSAGE)

    def test_embedded_or_multiple_newlines_raise(self):
        line = server_line()
        for value in (line + line, line + "\n", line + "\r\n"):
            with self.assertRaises(ValueError):
                parse_server_line(value)

    def test_duplicate_keys_raise_fixed_error(self):
        payload = '{"run":"x","run":"x","seq":0,"time_raw":1}'
        with self.assertRaises(ValueError) as context:
            parse_server_line(server_line(payload))
        self.assertEqual(str(context.exception), ERROR_MESSAGE)

    def test_nonfinite_numbers_raise_fixed_error(self):
        for payload in (
            '{"run":"x","seq":0,"time_raw":NaN}',
            '{"run":"x","seq":0,"time_raw":Infinity}',
            '{"run":"x","seq":0,"time_raw":1e999}',
        ):
            with self.assertRaises(ValueError) as context:
                parse_server_line(server_line(payload))
            self.assertEqual(str(context.exception), ERROR_MESSAGE)

    def test_string_number_and_float_seq_raise(self):
        for payload in (
            '{"run":"x","seq":0,"time_raw":"1.5"}',
            '{"run":"x","seq":0.0,"time_raw":1.5}',
        ):
            with self.assertRaises(ValueError):
                parse_server_line(server_line(payload))

    def test_scientific_notation_and_precision_match_original(self):
        for payload in (
            '{"run":"x","seq":0,"time_raw":1.25e3}',
            '{"run":"x","seq":1,"time_raw":1.23456789012345}',
            '{"run":"x","seq":2,"time_raw":-0.000001}',
        ):
            line = server_line(payload)
            self.assertEqual(parse_server_line(line), parse_line(MARKER + payload))

    def test_error_does_not_echo_payload(self):
        secret = "DO_NOT_ECHO_THIS_PAYLOAD"
        payload = '{"run":"' + secret + '","seq":0,"time_raw":NaN}'
        with self.assertRaises(ValueError) as context:
            parse_server_line(server_line(payload))
        self.assertEqual(str(context.exception), ERROR_MESSAGE)
        self.assertNotIn(secret, str(context.exception))


if __name__ == "__main__":
    unittest.main()
