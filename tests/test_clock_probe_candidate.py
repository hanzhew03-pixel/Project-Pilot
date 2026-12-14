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
OTHER_BATCH = "fedcba9876543210fedcba9876543210"
ENTRY_EXPORTS = {
    "PP_Observation_Init",
    "PP_Clock_StartCommand",
    "PP_Clock_StopCommand",
    "PP_Clock_Destroy",
}


def valid_batch(value):
    return len(value) == 32 and all(ch in "0123456789abcdef" for ch in value)


def extract_format(text):
    match = re.search(
        r'printl\(\s*format\(\s*"((?:\\.|[^"\\])*)"\s*,'
        r'\s*PP_CLOCK_BATCH\s*,\s*seq\s*,\s*raw\s*\)\s*\)',
        text,
        re.S,
    )
    if match is None:
        raise AssertionError("format string not found")
    return match.group(1).replace('\\"', '"')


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

    def render_entry(self, batch):
        self.assertTrue(valid_batch(batch))
        text = self.load_entry()
        self.assertEqual(text.count(PLACEHOLDER), 1)
        return text.replace(PLACEHOLDER, batch)

    def read_synthetic(self, fmt, batch, values, target, *,
                       timeout_s=40, single_blob=False):
        handle, name = tempfile.mkstemp(
            dir=str(LOGS_DIR), prefix="pp_clock_synthetic_", suffix=".jsonl"
        )
        os.close(handle)
        path = Path(name)
        self.addCleanup(path.unlink, missing_ok=True)
        driver = Driver(path)
        lines = format_lines(fmt, batch, values)
        if single_blob:
            driver.append(b"".join(lines))
        else:
            for data in lines:
                driver.append(data)
        return read_incremental_clock(
            path, target, clock=driver.clock, sleep=driver.sleep,
            timeout_s=timeout_s, poll_s=0.01,
            server_prefix=True, compare_units=True,
        )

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
        exports = re.findall(r"^global function (\w+)$", text, re.M)
        self.assertEqual(len(exports), len(set(exports)))
        self.assertEqual(set(exports), ENTRY_EXPORTS)
        manifest_exports = {c["Function"] for c in data["ConCommands"]}
        manifest_exports.add(script["ServerCallback"]["After"])
        manifest_exports.add(script["ServerCallback"]["Destroy"])
        self.assertEqual(set(exports), manifest_exports)
        self.assertNotIn("global function PP_Clock_Probe", text)
        self.assertIn("void function PP_Clock_Probe()", text)
        self.assertEqual(text.count("PP_Clock_StartCommand("), 1)
        self.assertEqual(text.count("thread PP_Clock_Probe()"), 1)

    def test_default_batch_is_rejected(self):
        text = self.load_entry()
        self.assertEqual(text.count(PLACEHOLDER), 1)
        self.assertIn(
            'const string PP_CLOCK_BATCH = "' + PLACEHOLDER + '"', text
        )
        self.assertEqual(
            text.count("const string PP_CLOCK_BATCH_PLACEHOLDER"), 0
        )
        self.assertNotIn('"draft_only"', text)
        self.assertIn("PP_CLOCK_BATCH.len() != 32", text)
        self.assertIn('"0123456789abcdef".find( ch )', text)

        rendered = self.render_entry(SYNTHETIC_BATCH)
        self.assertNotIn(PLACEHOLDER, rendered)
        match = re.search(
            r'const string PP_CLOCK_BATCH = "([^"]*)"', rendered
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), SYNTHETIC_BATCH)

        self.assertFalse(valid_batch(PLACEHOLDER))
        self.assertFalse(valid_batch("draft_only"))
        self.assertFalse(valid_batch("0123456789ABCDEF0123456789abcdef"))
        self.assertFalse(valid_batch("0123456789abcdef"))
        self.assertTrue(valid_batch(SYNTHETIC_BATCH))
        self.assertTrue(valid_batch(OTHER_BATCH))

    def test_control_structure_and_exports(self):
        text = self.load_entry()
        start = text.split("void function PP_Clock_StartCommand()", 1)[1]
        start = start.split("void function PP_Clock_StopCommand()", 1)[0]
        guard = (
            "if ( file.used || !PP_Clock_BatchIsValid() || "
            "!PP_Clock_Allowed() )"
        )
        self.assertIn(guard, start)
        self.assertLess(start.index(guard), start.index("file.used = true"))
        self.assertLess(
            start.index("file.used = true"),
            start.index("file.active = true"),
        )
        self.assertLess(
            start.index("file.active = true"),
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
        self.assertLess(
            probe.index("if ( !file.active || !PP_Clock_Allowed() )"),
            probe.index("break"),
        )
        self.assertIn("if ( seq < 30 )", probe)
        self.assertIn("wait 1.0", probe)

    def test_format_to_incremental_read_and_unit_comparison(self):
        rendered = self.render_entry(SYNTHETIC_BATCH)
        fmt = extract_format(rendered)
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
                summary = self.read_synthetic(
                    fmt, SYNTHETIC_BATCH, values, SYNTHETIC_BATCH
                )
                self.assertEqual(summary["samples"], 31)
                self.assertEqual(
                    summary["unit_comparison"]["hypothesis"], expected
                )
                if expected == "milliseconds_candidate":
                    self.assertFalse(summary["reliable"])

    def test_early_stop_is_unknown(self):
        rendered = self.render_entry(SYNTHETIC_BATCH)
        fmt = extract_format(rendered)
        summary = self.read_synthetic(
            fmt, SYNTHETIC_BATCH, [1.0 + seq for seq in range(30)],
            SYNTHETIC_BATCH,
        )
        self.assertEqual(summary["samples"], 30)
        self.assertEqual(summary["unit_comparison"]["hypothesis"], "unknown")

    def test_mismatched_batch_is_ignored_and_times_out(self):
        rendered = self.render_entry(SYNTHETIC_BATCH)
        fmt = extract_format(rendered)
        self.assertNotEqual(SYNTHETIC_BATCH, OTHER_BATCH)
        summary = self.read_synthetic(
            fmt, OTHER_BATCH, [1.0 + seq for seq in range(31)],
            SYNTHETIC_BATCH, timeout_s=5, single_blob=True,
        )
        self.assertEqual(summary["samples"], 0)
        self.assertIn("timeout", summary["issues"])
        self.assertNotIn("invalid_server_log_record", summary["issues"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "unknown"
        )

    def test_interspersed_other_batch_only_counts_target(self):
        rendered = self.render_entry(SYNTHETIC_BATCH)
        fmt = extract_format(rendered)
        target_lines = format_lines(
            fmt, SYNTHETIC_BATCH, [1.0 + seq for seq in range(31)]
        )
        other_lines = format_lines(
            fmt, OTHER_BATCH, [1.0 + seq for seq in range(31)]
        )
        handle, name = tempfile.mkstemp(
            dir=str(LOGS_DIR), prefix="pp_clock_synthetic_", suffix=".jsonl"
        )
        os.close(handle)
        path = Path(name)
        self.addCleanup(path.unlink, missing_ok=True)
        driver = Driver(path)
        for target, other in zip(target_lines, other_lines):
            driver.append(target + other)

        summary = read_incremental_clock(
            path, SYNTHETIC_BATCH, clock=driver.clock, sleep=driver.sleep,
            timeout_s=40, poll_s=0.01,
            server_prefix=True, compare_units=True,
        )
        self.assertEqual(summary["samples"], 31)
        self.assertTrue(summary["reliable"])
        self.assertEqual(
            summary["unit_comparison"]["hypothesis"], "seconds_candidate"
        )


if __name__ == "__main__":
    unittest.main()
