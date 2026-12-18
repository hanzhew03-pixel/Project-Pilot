import json
import unittest

from tools.jump_batch import summarize
from tools.stage_jump_probe import render, SOURCE, SCRIPT


def trace(patches=None, hz=60):
    for i in range(26*hz):
        t = i/hz
        age = (t-2) % 3
        air = t >= 2 and age < .9
        row = dict(version=1, session="test", source="server", map="mp_angel_city",
                   seq=i, time_s=100+t, grounded=not air, wall_running=False,
                   position=[0, 0, 375*age*(.9-age) if air else 0],
                   velocity=[0, 0, 337.5-750*age if air else 0],
                   jump_pressed=air and age == 0, forward=0, right=0)
        row.update((patches or {}).get(i, {}))
        yield json.dumps(row)


class JumpBatchTests(unittest.TestCase):
    def test_slots(self):
        result = summarize(trace())
        self.assertEqual(len(result), 8)
        for r in result[:6]:
            self.assertAlmostEqual(r["g_velocity"], 750)
            self.assertAlmostEqual(r["height"], 75.9375)
        self.assertEqual(result[6:], [{"reserved": True}]*2)

    def test_contamination(self):
        result = summarize(trace({130:dict(right=1), 300:dict(jump_pressed=False),
                                  490:dict(grounded=True), 1201:dict(wall_running=True)}))
        self.assertEqual([i for i, r in enumerate(result) if "reason" in r], [0,1,2,6])

    def test_low_rate_and_truncation(self):
        self.assertTrue(all("reason" in r for r in summarize(trace(hz=10))))
        with self.assertRaises(ValueError):
            summarize(list(trace())[:500])

    def test_stage(self):
        source = (SOURCE / SCRIPT).read_text(encoding="utf-8")
        text = render(source)
        for marker in ("WaitFrame()", "file.seq % 6", "IsAlive( player )",
                       "players.len() != 1", "mp_angel_city", "28.0"):
            self.assertIn(marker, text)
        with self.assertRaises(ValueError):
            render(text)
