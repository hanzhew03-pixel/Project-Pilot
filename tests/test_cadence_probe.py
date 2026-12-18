import hashlib
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest

from tools.cadence_probe import ORDER, SCRIPT, render, stage, summarize

BATCH = "a" * 32
PREFIX = "PP_CAD1 " + BATCH + " "


def sample():
    rows = ["START", "READY"]
    for i, mode in enumerate(ORDER):
        counts = "360 360 360 0 360 0.016667" if mode == "B" else "56 56 56 0 0 0.116667"
        rows.append(f"WIN {i} 6.000000 {counts}")
    return ["local " + PREFIX + r for r in rows + ["DONE"]]


class CadenceTests(unittest.TestCase):
    def test_staged_text(self):
        files = render(BATCH)
        self.assertEqual(len(files), 2)
        script = files[SCRIPT].decode()
        self.assertIn(PREFIX, script)
        self.assertEqual(script.count("wait 0"), 1)
        self.assertIn("phase < 6", script)
        self.assertIn("file.used = true", script)
        self.assertIn('GetMapName() != "mp_angel_city"', script)
        self.assertIn("players.len() == 1", script)
        self.assertEqual(script.count("printl("), 5)
        self.assertEqual(script.count("{"), script.count("}"))
        for bad in ("NSSaveFile", "SendInput", "PP_LIVE_V1", "ClientCommand", "__BATCH__"):
            self.assertNotIn(bad, script)
        meta = json.loads(next(data for path, data in files.items() if path.name == "mod.json"))
        self.assertNotIn("ConCommands", meta)
        self.assertEqual(meta["Scripts"][0]["RunOn"], "SERVER && MP")
        with self.assertRaises(ValueError):
            render("bad")

    def test_fresh_staging_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch("tools.cadence_probe.ROOT", Path(tmp)):
            a, b = stage(), stage()
            self.assertNotEqual(a["folder"], b["folder"])
            self.assertNotEqual(a["batch"], b["batch"])
            for info in (a, b):
                dest = Path(tmp) / info["folder"]
                self.assertTrue(dest.is_relative_to(Path(tmp) / "logs"))
                for path, data in render(info["batch"]).items():
                    self.assertEqual((dest / path).read_bytes(), data)
                    self.assertEqual(hashlib.sha256(data).hexdigest(), info["sha256"][path.name])

    def test_counts_use_pre_wait_anchor(self):
        result = summarize(["noise"] + sample(), BATCH)
        self.assertEqual(result["distinct_per_game_time_unit"], {"A": 9.3333, "B": 60, "C": 9.3333})
        self.assertEqual(result["windows"][0]["slow"], 56)
        self.assertEqual(result["windows"][1]["band"], 360)

    def test_zero_time_does_not_inflate_distinct(self):
        rows = sample()
        rows[2] = rows[2].replace("56 56 56", "58 58 56")
        w = summarize(rows, BATCH)["windows"][0]
        self.assertEqual((w["zero"], w["distinct_rate"]), (2, 9.3333))

    def test_reject_incomplete_duplicate_or_aborted(self):
        rows = sample()
        for invalid in (rows[:-1], rows[1:], rows[:3] + rows[4:], rows + rows,
                        rows + [PREFIX + "STOP respawn"], rows[:1] + [PREFIX + "STOP movement"] + rows[1:]):
            with self.assertRaises(ValueError):
                summarize(invalid, BATCH)
        with self.assertRaises(ValueError):
            summarize(rows, "b" * 32)

    def test_reject_invalid_counters(self):
        for bad in ("0 0 0", "56 55 56", "56 56 57", "5 5 5", "2050 2050 2050"):
            rows = sample()
            rows[2] = rows[2].replace("56 56 56", bad)
            with self.assertRaises(ValueError):
                summarize(rows, BATCH)
