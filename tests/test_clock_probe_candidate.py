import json
import os
from pathlib import Path
import re
import tempfile
import unittest

from tools.clock_incremental import LOGS_DIR, read_incremental_clock

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "northstar" / "drafts" / "clock_probe_0.0.3"
MANIFEST = PACKAGE / "mod.json.txt"
ENTRY = PACKAGE / "pp_clock_probe.gnut.txt"
LOG_PREFIX = "[2000-01-01] [00:00:00] [SCRIPT SV] [info] "
PLACEHOLDER = "__PP_CLOCK_BATCH_PLACEHOLDER__"
SYNTHETIC_BATCH = "0123456789abcdef0123456789abcdef"


def valid_batch(value):
    return (
        len(value) == 32
        and value not in (PLACEHOLDER, "draft_only")
        and all(ch in "0123456789abcdef" for ch in value)
    )


class Driver:
    def __init__(self, path):
        self.path = path
        self.now_ns = 0
        self.actions = []
        self.idle_advance_ns = 2_000_000_000

    def clock(self):
        return self.now_ns

    def append(self, data, advance_ns=1_000_000_000):
        self.actions.append((advance_ns, data))

    def sleep(self, seconds):
        if self.actions:
            advance_ns, data = self.actions.pop(0)
            self.now_ns += advance_ns
            with open(self.path, "ab") as stream:
                stream.write(data)
                stream.flush()
        else:
            self.now_ns += self.idle_advance_ns


def format_lines(fmt, batch, values):
    lines = []
    for seq, raw in enumerate(values):
        rendered = fmt % (batch, seq, raw)
        lines.append((LOG_PREFIX + rendered + "\n").encode("utf-8"))
    return lines


class ClockProbeCandidateTests(unittest.TestCase):
    def load_manifest(self):
        return json.loads(MANIFEST.read_text(encoding="utf-8"))

    def load_entry(self):
        return ENTRY.read_text(encoding="utf-8")

    def test_manifest_and_entry_are_consistent(self):
        self.assertTrue(PACKAGE.is_dir())
        for path in PACKAGE.iterdir():
            self.assertEqual(path.suffix, ".txt")
        data = self.load_manifest()
        self.assertEqual(data["Version"], "0.0.3")
        self.assertEqual(len(data["ConCommands"]), 2)
        self.assertEqual(
            [(c["Name"], c["Function"], c["Context"])
             for c in data["ConCommands"]],
            [
                ("pp_clock_start", "PP_Clock_StartCommand", "SERVER"),
                ("pp_clock_stop", "PP_Clock_StopCommand", "SERVER"),
            ],
        )
        self.assertEqual(len(data["Scripts"]), 1)
        script = data["Scripts"][0]
        self.assertEqual(script["RunOn"], "SERVER && MP")
        self.assertEqual(script["ServerCallback"], {
            "After": "PP_Observation_Init",
            "Destroy": "PP_Clock_Destroy",
        })
        self.assertTrue(
            (PACKAGE / (script["Path"] + ".txt")).is_file()
        )
        text = self.load_entry()
        for export in (
            "PP_Observation_Init", "PP_Clock_StartCommand",
            "PP_Clock_StopCommand", "PP_Clock_Destroy", "PP_Clock_Probe",
        ):
            self.assertIn("global function " + export, text)
        self.assertEqual(text.count("PP_Clock_StartCommand("), 1)
        self.assertEqual(text.count("thread PP_Clock_Probe()"), 1)

    def test_default_batch_is_rejected(self):
        text = self.load_entry()
        self.assertIn(
            'const string PP_CLOCK_BATCH = "' + PLACEHOLDER + '"', text
        )
        self.assertIn("PP_CLOCK_BATCH == PP_CLOCK_BATCH_PLACEHOLDER", text)
        self.assertIn('PP_CLOCK_BATCH == "draft_only"', text)
        self.assertIn("PP_CLOCK_BATCH.len() != 32", text)
        self.assertIn('"0123456789abcdef".find( ch )', text)
        self.assertFalse(valid_batch(PLACEHOLDER))
        self.assertFalse(valid_batch("draft_only"))
        self.assertFalse(valid_batch("0123456789ABCDEF0123456789abcdef"))
        self.assertFalse(valid_batch("0123456789abcdef"))
        self.assertTrue(valid_batch(SYNTHETIC_BATCH))

    def test_control_structure_and_exports(self):
        text = self.load_entry()
        start = text.split("void function PP_Clock_StartCommand()", 1)[1]
        start = start.split("void function PP_Clock_StopCommand()", 1)[0]
        self.assertLess(
            start.index("file.used"),
            start.index("PP_Clock_BatchIsValid()"),
        )
        self.assertLess(
            start.index("PP_Clock_BatchIsValid()"),
            start.index("thread PP_Clock_Probe()"),
        )
        self.assertNotIn("file.used = false", text)
        stop = text.split("void function PP_Clock_StopCommand()", 1)[1]
        stop = stop.split("void function PP_Clock_Destroy()", 1)[0]
        self.assertIn("file.active = false", stop)
        destroy = text.split("void function PP_Clock_Destroy()", 1)[1]
        self.assertIn("file.active = false", destroy)
        init = text.split("void function PP_Observation_Init()", 1)[1]
        init = init.split("void function PP_Clock_StartCommand()", 1)[0]
        code = "\n".join(line.split("//", 1)[0] for line in init.splitlines())
        self.assertEqual(code.replace("{", "").replace("}", "").strip(), "")
        probe = text.split("void function PP_Clock_Probe()", 1)[1]
        self.assertIn("for ( int seq = 0; seq < 31; seq++ )", probe)
        self.assertIn("if ( !file.active || !PP_Clock_Allowed() )", probe)
        self.assertIn("if ( seq < 30 )", probe)
        self.assertIn("wait 1.0", probe)

    def test_format_to_incremental_read_and_unit_comparison(self):
        text = self.load_entry()
        match = re.search(
            r'printl\(\s*format\(\s*"((?:\\.|[^"\\])*)"\s*,'
            r'\s*PP_CLOCK_BATCH\s*,\s*seq\s*,\s*raw\s*\)\s*\)',
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        fmt = match.group(1).replace('\\"', '"')
        self.assertIn("%s", fmt)
        self.assertIn("%d", fmt)
        self.assertIn("%.9f", fmt)

        cases = (
            ([1.0 + seq for seq in range(31)], "seconds_candidate"),
            ([1000.0 * (seq + 1) for seq in range(31)],
             "milliseconds_candidate"),
        )
        for values, expected in cases:
            with self.subTest(expected=expected):
                handle, name = tempfile.mkstemp(
                    dir=str(LOGS_DIR), prefix="pp_clock_synthetic_",
                    suffix=".jsonl",
                )
                os.close(handle)
                path = Path(name)
                self.addCleanup(path.unlink, missing_ok=True)
                driver = Driver(path)
                for data in format_lines(fmt, SYNTHETIC_BATCH, values):
                    driver.append(data)

                summary = read_incremental_clock(
                    path, SYNTHETIC_BATCH, clock=driver.clock,
                    sleep=driver.sleep, timeout_s=40, poll_s=0.01,
                    server_prefix=True, compare_units=True,
                )
                self.assertEqual(summary["samples"], 31)
                self.assertEqual(
                    summary["unit_comparison"]["hypothesis"], expected
                )
                if expected == "milliseconds_candidate":
                    self.assertFalse(summary["reliable"])

    def test_early_stop_is_unknown(self):
        text = self.load_entry()
        match = re.search(
            r'format\(\s*"((?:\\.|[^"\\])*)"\s*,'
            r'\s*PP_CLOCK_BATCH\s*,\s*seq\s*,\s*raw\s*\)',
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        fmt = match.group(1).replace('\\"', '"')
        handle, name = tempfile.mkstemp(
            dir=str(LOGS_DIR), prefix="pp_clock_synthetic_", suffix=".jsonl"
        )
        os.close(handle)
        path = Path(name)
        self.addCleanup(path.unlink, missing_ok=True)
        driver = Driver(path)
        values = [1.0 + seq for seq in range(30)]
        for data in format_lines(fmt, SYNTHETIC_BATCH, values):
            driver.append(data)

        summary = read_incremental_clock(
            path, SYNTHETIC_BATCH, clock=driver.clock,
            sleep=driver.sleep, timeout_s=40, poll_s=0.01,
            server_prefix=True, compare_units=True,
        )
        self.assertEqual(summary["samples"], 30)
        self.assertEqual(summary["unit_comparison"]["hypothesis"], "unknown")


if __name__ == "__main__":
    unittest.main()
