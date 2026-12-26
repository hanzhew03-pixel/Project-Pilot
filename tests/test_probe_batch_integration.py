"""End-to-end checks for the offline, anonymous batch interface."""
from io import BytesIO, StringIO
import json
from pathlib import Path
import unittest

from tools.client_probe_triage import triage
from tools.probe_batch_cli import main
from tests.test_client_probe_log_extract import ROUND, render_failure

PREFIX = "[2026-01-01] [12:00:00] [SCRIPT CL] [info] "


class ProbeBatchIntegration(unittest.TestCase):
    def invoke(self, raw, *, valid=True):
        out, err = StringIO(), StringIO()
        result = main([], BytesIO(raw), out, err)
        if not valid:
            self.assertEqual((result, out.getvalue(), err.getvalue()),
                             (2, "", "invalid batch\n"))
            return
        self.assertEqual((result, err.getvalue()), (0, ""))
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertNotIn(ROUND, out.getvalue())
        return json.loads(out.getvalue())

    @staticmethod
    def line():
        text = PREFIX + render_failure(reason="unknown_state") + "\n"
        row = triage(text.encode("ascii"), None, ROUND)
        return json.dumps(row, separators=(",", ":")).encode("ascii")

    def test_legacy_replay(self):
        result = self.invoke(self.line() + b"\r\n")
        self.assertEqual(result["early_unknown_missing_state"], 1)
        self.assertEqual(result["counts"]["read_sum"], 0)
        self.assertEqual(result["state_histogram"], {})

    def test_no_partial_output(self):
        good = self.line() + b"\n"
        for suffix in (b'\n', b'{"private":"do-not-copy"}\n',
                       good.replace(b'{"kind":', b'{"kind":"ignored","kind":'),
                       good[:-1], b"[" * 1400 + b"]" * 1400 + b"\n",
                       good.replace(b'"reads":0', b'"reads":false')):
            self.invoke(good + suffix, valid=False)

    def test_exact_byte_and_row_limits(self):
        row = self.line().ljust(255) + b"\n"
        self.assertEqual(self.invoke(row * 4096)["counts"]["total"], 4096)
        self.invoke(b" " + row * 4096, valid=False)
        self.invoke((self.line() + b"\n") * 4097, valid=False)
        self.invoke(self.line().ljust(4095) + b"\n")
        self.invoke(self.line().ljust(4096) + b"\n", valid=False)

    def test_documented_input(self):
        raw = (Path(__file__).resolve().parents[1] / "docs" /
               "probe_batch_example.jsonl").read_bytes()
        data = self.invoke(raw)
        self.assertEqual(data["counts"]["total"], 3)
        self.assertEqual(data["counts"]["read_sum"], 3)
        self.assertEqual(data["early_unknown_missing_state"], 1)
        self.assertEqual(data["state_histogram"], {"0": 1})
        self.assertEqual(data["read_rows"], 1)
