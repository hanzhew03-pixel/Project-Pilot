import re
from pathlib import Path
import unittest

from tools.clock_log_adapter import parse_server_line

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "northstar" / "drafts" / "clock_probe.gnut.txt"
MODS = ROOT / "northstar" / "mods"
LOG_PREFIX = "[2000-01-01] [00:00:00] [SCRIPT SV] [info] "


class ClockProbeDraftTests(unittest.TestCase):
    def load(self):
        return DRAFT.read_text(encoding="utf-8")

    def test_draft_is_not_in_mods_or_registered(self):
        self.assertTrue(DRAFT.is_file())
        self.assertFalse(DRAFT.resolve().is_relative_to(MODS.resolve()))
        self.assertEqual(DRAFT.suffix, ".txt")

        text = self.load()
        for forbidden in (
            "ConCommands", "ServerCallback", "PP_Observation_Init",
            "global function", "mod.json",
        ):
            self.assertNotIn(forbidden, text)
        self.assertEqual(text.count("PP_Clock_StartCommand("), 1)
        self.assertEqual(text.count("thread PP_Clock_Probe()"), 1)

    def test_single_use_lock_precedes_thread_start(self):
        text = self.load()
        self.assertIn("void function PP_Clock_StartCommand()", text)
        body = text.split(
            "void function PP_Clock_StartCommand()", 1
        )[1].split("void function PP_Clock_StopCommand()", 1)[0]
        lock_check = body.index("if ( file.used || !PP_Clock_Allowed() )")
        used_set = body.index("file.used = true")
        active_set = body.index("file.active = true")
        thread_start = body.index("thread PP_Clock_Probe()")
        self.assertLess(lock_check, used_set)
        self.assertLess(used_set, thread_start)
        self.assertLess(active_set, thread_start)
        self.assertNotIn("file.used = false", text)

    def test_probe_loop_checks_and_bounds_wait(self):
        text = self.load()
        self.assertIn("void function PP_Clock_Probe()", text)
        body = text.split("void function PP_Clock_Probe()", 1)[1]
        self.assertIn("for ( int seq = 0; seq < 31; seq++ )", body)
        self.assertIn(
            "if ( !file.active || !PP_Clock_Allowed() )", body
        )
        check_at = body.index(
            "if ( !file.active || !PP_Clock_Allowed() )"
        )
        time_at = body.index("float raw = Time()")
        print_at = body.index("printl(")
        self.assertLess(check_at, time_at)
        self.assertLess(time_at, print_at)
        self.assertIn("if ( seq < 30 )", body)
        self.assertIn("wait 1.0", body)
        self.assertIn("file.active = false", body)
        self.assertEqual(body.count("wait 1.0"), 1)

    def test_format_string_yields_31_parseable_protocol_lines(self):
        text = self.load()
        match = re.search(
            r'printl\(\s*format\(\s*"((?:\\.|[^"\\])*)"\s*,'
            r'\s*seq\s*,\s*raw\s*\)\s*\)',
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        fmt = match.group(1).replace('\\"', '"')
        self.assertIn("%d", fmt)
        self.assertIn("%.9f", fmt)
        self.assertIn("PP_CLOCK_V1", fmt)

        for seq in range(31):
            raw = 1.1234567894 + seq * 1.5
            rendered = fmt.replace("%d", str(seq)).replace(
                "%.9f", f"{raw:.9f}"
            )
            row = parse_server_line(LOG_PREFIX + rendered + "\n")
            self.assertIsNotNone(row)
            self.assertEqual(row["run"], "draft_only")
            self.assertEqual(row["seq"], seq)
            self.assertEqual(row["time_raw"], float(f"{raw:.9f}"))
            self.assertNotIn("time_s", row)


if __name__ == "__main__":
    unittest.main()
