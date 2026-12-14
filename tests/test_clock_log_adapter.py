import unittest

from tools.check_clock import MARKER, parse_line
from tools.clock_log_adapter import ERROR_MESSAGE, parse_server_line

PREFIX = "[2000-01-02] [03:04:05] [SCRIPT SV] [info] "
PAYLOAD = '{"run":"synthetic","seq":3,"time_raw":1.25}'


def server_line(payload=PAYLOAD, prefix=PREFIX, ending="\n"):
    return prefix + MARKER + payload + ending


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
