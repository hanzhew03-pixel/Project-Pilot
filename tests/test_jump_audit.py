import json
import unittest

from tools.jump_audit import audit


def trace(g=750., speed=340., patches=None):
    for i in range(56):
        t = (i-29)*.1 + .05 + (.005 if i % 2 else 0)
        air = 29 <= i <= 37
        row = dict(version=1, session="test", source="server", map="mp_angel_city",
                   seq=i, time_s=100+t, grounded=not air, wall_running=False,
                   position=[0, 0, 428+(speed*t-g*t*t/2 if air else 0)],
                   velocity=[0, 0, speed-g*t if air else 0],
                   jump_pressed=i == 29, forward=0, right=0)
        row.update((patches or {}).get(i, {}))
        yield json.dumps(row)


class JumpAuditTests(unittest.TestCase):
    def test_nonuniform(self):
        for g, speed in [(750, 340), (700, 320)]:
            r = audit(trace(g, speed))
            for k in ("g_velocity", "g_position", "g_rise", "g_fall"):
                self.assertAlmostEqual(r[k], g)
            self.assertAlmostEqual(r["estimated_apex"], speed**2/(2*g))
            self.assertAlmostEqual(r["equivalent_launch"], speed)
            self.assertTrue(r["roots_in_windows"])
            self.assertAlmostEqual(r["max_v_disagreement"], 0)
            self.assertEqual(r["conditional_gap"] > 0, g == 700)

    def test_velocity_bias(self):
        r = audit(trace(patches={33: dict(velocity=[0, 0, 9])}))
        self.assertGreater(r["max_v_disagreement"], 5)
        self.assertAlmostEqual(r["g_position"], 750)

    def test_reject(self):
        for i, patch in [(31, dict(wall_running=True)), (32, dict(jump_pressed=True)),
                         (34, dict(velocity=[0, 0, 500])), (38, dict(position=[0, 0, 430])),
                         (33, dict(grounded=None)), (32, dict(time_s=100.30))]:
            with self.assertRaises(ValueError):
                audit(trace(patches={i: patch}))
