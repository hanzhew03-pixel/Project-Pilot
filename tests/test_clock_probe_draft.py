import re
from pathlib import Path
import unittest

from tools.clock_hypotheses import compare_clock_units
from tools.clock_log_adapter import parse_server_line

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "northstar" / "drafts" / "clock_probe.gnut.txt"
MODS = ROOT / "northstar" / "mods"
LOG_PREFIX = "[2000-01-01] [00:00:00] [SCRIPT SV] [info] "


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def validate_draft(text):
    """显式匹配固定草案的控制语句与相邻关系；忽略排版空白。"""
    flat = compact(text)
    assert (
        'bool function PP_Clock_Allowed() { '
        'return GetMapName() == "mp_angel_city" && '
        'GetPlayerArray().len() == 0 }'
    ) in flat
    assert (
        "void function PP_Clock_StartCommand() { "
        "if ( file.used || !PP_Clock_Allowed() ) return "
        "file.used = true file.active = true "
        "thread PP_Clock_Probe() }"
    ) in flat
    assert (
        "void function PP_Clock_StopCommand() { "
        "file.active = false }"
    ) in flat

    probe = flat.split("void function PP_Clock_Probe()", 1)[1]
    assert "for ( int seq = 0; seq < 31; seq++ )" in probe
    assert "if ( !file.active || !PP_Clock_Allowed() ) break" in probe
    assert "float raw = Time()" in probe
    assert "if ( seq < 30 ) wait 1.0" in probe
    assert probe.count("wait 1.0") == 1
    check_at = probe.index("if ( !file.active || !PP_Clock_Allowed() ) break")
    time_at = probe.index("float raw = Time()")
    print_at = probe.index("printl(")
    assert check_at < time_at < print_at
    assert probe.rstrip().endswith("} file.active = false }")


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

    def test_draft_control_structure(self):
        validate_draft(self.load())

    def test_in_memory_variants_are_rejected(self):
        text = self.load()
        variants = [
            text.replace("GetPlayerArray().len() == 0", "true"),
            text.replace("break", "continue", 1),
            text.replace(
                "if ( seq < 30 )\n            wait 1.0",
                'if ( seq < 30 )\n            printl( "unexpected" )\n'
                "        wait 1.0",
                1,
            ),
            text.replace(
                "void function PP_Clock_StopCommand()\n{\n"
                "    file.active = false\n}",
                "void function PP_Clock_StopCommand()\n{\n"
                "    file.active = true\n}",
                1,
            ),
        ]
        for variant in variants:
            self.assertNotEqual(variant, text)
            with self.assertRaises(AssertionError):
                validate_draft(variant)
        self.assertEqual(self.load(), text)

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
            rendered = fmt % (seq, raw)
            row = parse_server_line(LOG_PREFIX + rendered + "\n")
            self.assertIsNotNone(row)
            self.assertEqual(row["run"], "draft_only")
            self.assertEqual(row["seq"], seq)
            self.assertEqual(row["time_raw"], float(f"{raw:.9f}"))
            self.assertNotIn("time_s", row)

    def test_protocol_records_support_unit_candidates(self):
        text = self.load()
        match = re.search(
            r'printl\(\s*format\(\s*"((?:\\.|[^"\\])*)"\s*,'
            r'\s*seq\s*,\s*raw\s*\)\s*\)',
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        fmt = match.group(1).replace('\\"', '"')

        def build(values):
            rows = []
            for seq, raw in enumerate(values):
                row = parse_server_line(
                    LOG_PREFIX + (fmt % (seq, raw)) + "\n"
                )
                rows.append({
                    "seq": row["seq"],
                    "time_raw": row["time_raw"],
                    "received_ns": 5_000_000_000 + seq * 1_000_000_000,
                })
            return rows

        seconds = build([1.0 + seq for seq in range(31)])
        milliseconds = build([1000.0 * (seq + 1) for seq in range(31)])
        self.assertEqual(
            compare_clock_units(seconds, [])["hypothesis"],
            "seconds_candidate",
        )
        self.assertEqual(
            compare_clock_units(milliseconds, [])["hypothesis"],
            "milliseconds_candidate",
        )
        self.assertEqual(
            compare_clock_units(seconds[:30], [])["hypothesis"],
            "unknown",
        )


if __name__ == "__main__":
    unittest.main()
