import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import client_probe_log_extract as ext

ROUND = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"

FIELDS = (
    "source", "reason", "saw_prematch", "saw_dropship", "saw_playing",
    "saw_detached", "wait_wakes", "wait_resets", "wait_stable",
    "formal_wakes", "formal_reads", "intervals", "positive_intervals",
    "zero_intervals", "pos_reads", "vel_reads", "grounded_reads",
    "time_reads", "grounded_true", "zero_run_max", "time_first",
    "time_last", "dt_min", "dt_max",
)
FLOATS = {"time_first", "time_last", "dt_min", "dt_max"}


def complete_fields(**overrides):
    values = dict(
        source="client", reason="complete",
        saw_prematch=1, saw_dropship=1, saw_playing=1, saw_detached=1,
        wait_wakes=40, wait_resets=2, wait_stable=32,
        formal_wakes=201, formal_reads=201, intervals=200,
        positive_intervals=198, zero_intervals=2,
        pos_reads=201, vel_reads=201, grounded_reads=201, time_reads=201,
        grounded_true=201, zero_run_max=1,
        time_first=1.0, time_last=20.8, dt_min=0.0, dt_max=0.1,
    )
    values.update(overrides)
    return values


def render(round_id=ROUND, **overrides):
    values = complete_fields(**overrides)
    tokens = ["PP_CLIENT_PROBE_V3", round_id]
    for key in FIELDS:
        value = values[key]
        tokens.append(f"{key}={float(value):.6f}" if key in FLOATS else f"{key}={value}")
    return " ".join(tokens)


def failure_fields(**overrides):
    values = dict(
        source="client", reason="prematch_missing",
        saw_prematch=0, saw_dropship=0, saw_playing=0, saw_detached=0,
        wait_wakes=1, wait_resets=0, wait_stable=0,
        formal_wakes=0, formal_reads=0, intervals=0,
        positive_intervals=0, zero_intervals=0,
        pos_reads=0, vel_reads=0, grounded_reads=0, time_reads=0,
        grounded_true=0, zero_run_max=0,
        time_first=0.0, time_last=0.0, dt_min=0.0, dt_max=0.0,
    )
    values.update(overrides)
    return values


def render_failure(round_id=ROUND, **overrides):
    values = failure_fields(**overrides)
    tokens = ["PP_CLIENT_PROBE_V3", round_id]
    for key in FIELDS:
        value = values[key]
        tokens.append(f"{key}={float(value):.6f}" if key in FLOATS else f"{key}={value}")
    return " ".join(tokens)


class ClientProbeLogExtractTests(unittest.TestCase):
    def test_in_memory_scan_finds_summary_not_only_last_line(self):
        good = render()
        raw = (
            "noise before\n"
            "[2026 synthetic prefix] " + good + "\n"
            "noise after summary\n"
        )
        result = ext.extract_summary(raw.encode("ascii"), ROUND)
        self.assertTrue(result["complete"])
        self.assertEqual((result["formal_reads"], result["intervals"]), (201, 200))
        crlf = raw.replace("\n", "\r\n").encode("ascii")
        self.assertEqual(ext.extract_summary(crlf, ROUND), result)
        self.assertEqual(ext.extract_summary(raw, ROUND), result)
        # A summary on the first line followed by unrelated lines still works.
        self.assertTrue(ext.extract_summary((good + "\nlast unrelated\n").encode(), ROUND)["complete"])
        for key in result:
            self.assertNotIn("hz", key)
            self.assertNotIn("rate", key)
            self.assertNotIn("round_id", key)
            self.assertNotIn("source_update", key)
        for hidden in ("round", "round_id", "raw_line", "line"):
            self.assertNotIn(hidden, result)

    def test_temporary_synthetic_log_accepts_valid_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic_client.log"
            raw = ("header\n" + render_failure() + "\ntrailing noise\n").encode("ascii")
            path.write_bytes(raw)
            result = ext.extract_summary(path.read_bytes(), ROUND)
        self.assertFalse(result["complete"])
        self.assertEqual(result["reason"], "prematch_missing")
        self.assertEqual(result["formal_reads"], 0)
        self.assertEqual(result["wait_wakes"], 1)

    def test_missing_truncated_and_tail_incomplete_rejected(self):
        good = render()
        bad = [
            "",
            "noise only\n",
            "source=client reason=complete\n",  # looks payload-like, no marker
            good,  # no final newline
            good + "\nnoise without newline",
            good[:-10] + "\n",  # truncated summary field
            (good + "\n")[:-1],
            "\n\n",
        ]
        for raw in bad:
            with self.subTest(raw=raw[:80]), self.assertRaises(ValueError):
                ext.extract_summary(raw.encode("ascii"), ROUND)

    def test_wrapped_failure_cannot_hide_beside_success(self):
        failure = render_failure()
        for index in range(1, len(ext.TOKEN)):
            wrapped = failure[:index] + "\r\n" + failure[index:]
            for pair in ((wrapped, render()), (render(), wrapped)):
                with self.subTest(index=index, first=pair[0][:20]), self.assertRaises(ValueError):
                    ext.extract_summary("\n".join(pair) + "\n", ROUND)

    def test_duplicate_and_failure_then_success_rejected(self):
        complete = render()
        failure = render_failure()
        for raw in (
            complete + "\n" + complete + "\n",
            failure + "\n" + complete + "\n",
            complete + "\n" + failure + "\n",
            "noise\n" + failure + "\nnoise\n" + complete + "\nnoise\n",
        ):
            with self.subTest(raw=raw[:120]), self.assertRaises(ValueError):
                ext.extract_summary(raw.encode("ascii"), ROUND)

    def test_other_round_protocol_and_cross_segment_markers_rejected(self):
        good = render()
        other = render(round_id=OTHER)
        v2 = good.replace("PP_CLIENT_PROBE_V3 " + ROUND, "PP_CLIENT_PROBE_V2 " + ROUND)
        bad = [
            other + "\n",
            good + "\n" + other + "\n",
            other + "\n" + good + "\n",
            v2 + "\n",
            good + "\n" + v2 + "\n",
            good + " " + good + "\n",  # two markers on one line
            good + good + "\n",
            # Summary split across two newline-separated segments.
            good[:80] + "\n" + good[80:] + "\n",
            # Marker itself split across a newline.
            "PP_CLIENT_PROBE_\n" + "V3 " + ROUND + " source=client\n",
            "PP_CLIENT_PROBE_V3\n" + ROUND + " source=client\n",
            # Unknown/future protocol marker.
            good.replace("PP_CLIENT_PROBE_V3", "PP_CLIENT_PROBE_V4") + "\n",
        ]
        for raw in bad:
            with self.subTest(raw=raw[:120]), self.assertRaises(ValueError):
                ext.extract_summary(raw.encode("ascii"), ROUND)
        # A valid earlier summary cannot be rescued by ignoring a later bad marker.
        with self.assertRaises(ValueError):
            ext.extract_summary((good + "\nPP_CLIENT_PROBE_V3 broken\n").encode(), ROUND)

    def test_invalid_encoding_size_and_control_chars_rejected(self):
        good = render()
        for raw in (
            b"\xff\xfe\n",
            (good + "\x00\n").encode("ascii"),
            (good + "\r\r\n").encode("ascii"),
            b"x" * (ext.MAX_BYTES + 1),
        ):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                ext.extract_summary(raw, ROUND)
        with self.assertRaises(ValueError):
            ext.extract_summary((good + "\n").encode(), "bad")
        with self.assertRaises(ValueError):
            ext.extract_summary((good + "\n").encode(), OTHER)

    def test_cli_valid_failure_and_rejection_do_not_echo_raw(self):
        valid = (render() + "\n").encode("ascii")
        out = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(valid))), \
                contextlib.redirect_stdout(out):
            ext.main(["--check", ROUND])
        self.assertTrue(json.loads(out.getvalue())["complete"])
        failure = (render_failure() + "\n").encode("ascii")
        out = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(failure))), \
                contextlib.redirect_stdout(out):
            ext.main(["--check", ROUND])
        data = json.loads(out.getvalue())
        self.assertFalse(data["complete"])
        self.assertEqual(data["reason"], "prematch_missing")
        bad = (render(round_id=OTHER) + "\n").encode("ascii")
        err = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(bad))), \
                contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as status:
                ext.main(["--check", ROUND])
        self.assertEqual(status.exception.code, 2)
        message = err.getvalue()
        self.assertNotIn(OTHER, message)
        self.assertNotIn(ROUND, message)
        self.assertNotIn("PP_CLIENT_PROBE_V3", message)
        self.assertNotIn("source=client", message)


if __name__ == "__main__":
    unittest.main()
