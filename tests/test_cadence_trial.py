import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_cadence_probe import BATCH, sample
from tools.cadence_preflight import MARKER_NAME, init_record
from tools.cadence_probe import SCRIPT, stage
from tools.cadence_trial import READY_TIMEOUT, RESULT_NAME, WINDOW, check_result, trial_files


def result_bytes():
    lines = [row.removeprefix("local ").replace("6.000000", "3.000000")
             .replace("360", "180").replace("56 56 56", "28 28 28") for row in sample()]
    return ("\n".join(lines) + "\n").encode("ascii")


class TrialTests(unittest.TestCase):
    def test_terminal_write_only(self):
        data = trial_files(BATCH)
        text = data[SCRIPT].decode()
        self.assertEqual(text.count("NSSaveFile("), 2)
        self.assertIn("prev - start < 3.0", text)
        callback = text.split("void function PP_Cadence_Respawn( entity player )")[1]
        self.assertLess(callback.index('GetMapName() != "mp_angel_city"'), callback.index("file.used = true"))
        self.assertIn(MARKER_NAME, text)
        self.assertIn(init_record(BATCH).decode(), text)
        self.assertIn(RESULT_NAME, text)
        self.assertIn('file.summary += line + "\\n"', text)
        self.assertEqual(text.count("file.active = false\n    PP_Cadence_Emit("), 2)
        loop = text.split("while ( prev - start")[1].split('prev = now')[0]
        for name in ("printl(", "NSSaveFile", "PP_Cadence_Emit("):
            self.assertNotIn(name, loop)
        self.assertEqual(text.count("{"), text.count("}"))
        config = json.loads(data[Path("mod.json")])
        self.assertEqual(config["Version"], "0.1.3")
        self.assertNotIn("ConCommands", config)
        self.assertEqual(config["Scripts"][0]["RunOn"], "SERVER && MP")

    def test_intro_budget_and_guards(self):
        source = trial_files(BATCH)[SCRIPT].decode()
        self.assertIn("Time() - entered > 22.0", source)
        self.assertNotIn("Time() - entered > 12.0", source)
        self.assertIn('PP_Cadence_Stop( "initial_context" )', source)
        for guard in ("Time() - stableSince >= 1.2", "dt > 0.25", "now - entered > 52.0",
                      "!player.IsOnGround()", "Length( player.GetVelocity() ) >= 1.0",
                      "Length( player.GetOrigin() - anchor ) > 0.2"):
            self.assertIn(guard, source)
        # Synthetic budget for the observed timeline in 066, not a live timer.
        self.assertGreater(READY_TIMEOUT, 15 + 1.2)
        self.assertLess(11 + READY_TIMEOUT + 6 * (WINDOW + 0.25), 55)

    def test_reject_previous_version_window(self):
        with self.assertRaises(ValueError):
            check_result(result_bytes().replace(b"3.000000", b"4.000000"), BATCH)

    def test_fresh_trial_independent_of_legacy(self):
        with tempfile.TemporaryDirectory() as tmp, patch("tools.cadence_probe.ROOT", Path(tmp)):
            old, new = stage(), stage(renderer=trial_files)
            self.assertNotEqual(old["folder"], new["folder"])
            self.assertNotIn(MARKER_NAME, (Path(tmp) / old["folder"] / SCRIPT).read_text())
            for path, content in trial_files(new["batch"]).items():
                self.assertEqual((Path(tmp) / new["folder"] / path).read_bytes(), content)

    def test_lf_and_crlf(self):
        raw = result_bytes()
        a = check_result(raw, BATCH)
        self.assertEqual(a, check_result(raw.replace(b"\n", b"\r\n"), BATCH))
        self.assertEqual(len(a["windows"]), 6)
        self.assertEqual(a["distinct_per_game_time_unit"]["B"], 60)

    def test_bad_result_never_completes(self):
        raw = result_bytes()
        for bad in (b"", raw.replace(b"3.000000", b"6.000000"), raw[:-1], raw + raw, raw.replace(b"DONE", b"STOP movement"),
                    raw.replace(b"WIN 1", b"WIN 2"), raw.replace(b"WIN 1", b"WIN 1\x00"),
                    raw.replace(BATCH.encode(), b"b"*32, 1), b"x"*4096 + raw,
                    raw.replace(b"READY", b"READY\xff"), raw.replace(b"WIN 1", b"WIN 1\r")):
            with self.assertRaises(ValueError):
                check_result(bad, BATCH)
