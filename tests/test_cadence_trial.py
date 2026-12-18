import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_cadence_probe import BATCH, sample
from tools.cadence_preflight import MARKER_NAME, init_record
from tools.cadence_probe import SCRIPT, stage
from tools.cadence_trial import RESULT_NAME, check_result, trial_files


def result_bytes():
    lines = [row.removeprefix("local ").replace("6.000000", "4.000000")
             .replace("360", "240").replace("56 56 56", "37 37 37") for row in sample()]
    return ("\n".join(lines) + "\n").encode("ascii")


class TrialTests(unittest.TestCase):
    def test_terminal_write_only(self):
        data = trial_files(BATCH)
        text = data[SCRIPT].decode()
        self.assertEqual(text.count("NSSaveFile("), 2)
        self.assertIn("prev - start < 4.0", text)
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
        self.assertEqual(config["Version"], "0.1.2")
        self.assertNotIn("ConCommands", config)
        self.assertEqual(config["Scripts"][0]["RunOn"], "SERVER && MP")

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
        for bad in (b"", raw.replace(b"4.000000", b"6.000000"), raw[:-1], raw + raw, raw.replace(b"DONE", b"STOP movement"),
                    raw.replace(b"WIN 1", b"WIN 2"), raw.replace(b"WIN 1", b"WIN 1\x00"),
                    raw.replace(BATCH.encode(), b"b"*32, 1), b"x"*4096 + raw,
                    raw.replace(b"READY", b"READY\xff"), raw.replace(b"WIN 1", b"WIN 1\r")):
            with self.assertRaises(ValueError):
                check_result(bad, BATCH)
