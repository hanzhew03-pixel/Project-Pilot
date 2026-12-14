import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import tools.clock_synthetic_integration as integration
from tools.clock_synthetic_integration import (
    merge_writer_result,
    wait_for_writer,
)


class FakeWriter:
    def __init__(self, returncode=0, timeout=False):
        self.returncode = returncode
        self.timeout = timeout
        self.killed = False
        self.calls = []

    def communicate(self, timeout=None):
        self.calls.append(timeout)
        if self.timeout and not self.killed:
            raise subprocess.TimeoutExpired("writer", timeout)
        return None, None

    def kill(self):
        self.killed = True
        self.returncode = -9


class IntegrationResultTests(unittest.TestCase):
    def setUp(self):
        self.summary = {
            "samples": 31,
            "receive_span_ns": 30_000_000_000,
            "min_receive_interval_ns": 1_000_000_000,
            "max_receive_interval_ns": 1_000_000_000,
            "raw_increment": 30,
            "ratio_raw_per_second": 1.0,
            "issues": [],
            "reliable": True,
        }

    def test_writer_failure_marks_unreliable(self):
        result = merge_writer_result(self.summary, 1, False)
        self.assertFalse(result["reliable"])
        self.assertIn("writer_failed", result["issues"])
        self.assertEqual(result["writer_returncode"], 1)
        self.assertNotIn("writer_stdout", result)

    def test_writer_wait_timeout_marks_unreliable(self):
        writer = FakeWriter(timeout=True)
        timed_out, returncode = wait_for_writer(writer, timeout=0.1)
        self.assertTrue(timed_out)
        self.assertTrue(writer.killed)
        self.assertEqual(returncode, -9)

        result = merge_writer_result(self.summary, returncode, timed_out)
        self.assertFalse(result["reliable"])
        self.assertIn("writer_wait_timeout", result["issues"])
        self.assertNotIn("writer_stdout", result)

    def test_writer_success_preserves_reader_result(self):
        writer = FakeWriter(returncode=0)
        timed_out, returncode = wait_for_writer(writer, timeout=0.1)
        self.assertFalse(timed_out)
        result = merge_writer_result(self.summary, returncode, timed_out)
        self.assertTrue(result["reliable"])
        self.assertEqual(result["issues"], [])
        self.assertFalse(result["writer_wait_timeout"])
        self.assertNotIn("writer_stdout", result)

    def test_main_merges_writer_failure_and_keeps_output_consistent(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory(
            dir=str(integration.LOGS_DIR), prefix="pp_clock_test_"
        ) as directory:
            logs = Path(directory)
            with patch.object(integration, "LOGS_DIR", logs), \
                    patch.object(
                        integration.time, "strftime", return_value="fixed"
                    ), \
                    patch.object(integration.os, "getpid", return_value=123), \
                    patch.object(
                        integration.subprocess, "Popen",
                        return_value=FakeWriter(returncode=1),
                    ), \
                    patch.object(
                        integration, "read_incremental_clock",
                        return_value=self.summary,
                    ):
                with contextlib.redirect_stdout(output):
                    code = integration.main()
            summary_path = logs / (
                "pp_clock_synthetic_fixed_123.summary.json"
            )
            console = json.loads(output.getvalue())
            stored = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(code, 1)
        self.assertEqual(console, stored)
        self.assertFalse(console["reliable"])
        self.assertIn("writer_failed", console["issues"])
        self.assertNotIn("writer_stdout", console)


if __name__ == "__main__":
    unittest.main()
