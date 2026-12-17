import json
import unittest
from tools.speed_retention import summarize


def stream(low=False, gap=False):
    for i in range(16):
        v = 100 if low else (200 if 2 <= i < 4 else 300)
        yield json.dumps(dict(version=1, session="s", source="server",
            map="mp_angel_city", seq=i, time_s=i/10 + int(gap and i>=5),
            velocity=[0,v,900], position=[0,0,0], grounded=i>=2,
            wall_running=True if i<2 else False, jump_pressed=i==2,
            forward=None, right=None))


class RetentionTests(unittest.TestCase):
    def test_speed(self):
        result = summarize(stream())
        self.assertAlmostEqual(result["mean_speed"], 300-20/1.5)
        self.assertAlmostEqual(result["fast_pct"], 100*(1-.22/1.5))
        for key in ("wall_exit","jump_event","landing"):
            event = result["events"][key]
            self.assertAlmostEqual(event["median_min_pct"], 200/3)
            self.assertAlmostEqual(event["median_recovery_s"], .2)
            self.assertEqual(event["recovered"], 1)

    def test_exclusions(self):
        for opt, reason in [({"low":True},"low_entry"), ({"gap":True},"incomplete")]:
            event = summarize(stream(**opt))["events"]["landing"]
            self.assertEqual(event[reason], 1)
            self.assertIsNone(event["median_min_pct"])
        self.assertEqual(summarize(stream())["events"]["wall_enter"]["valid"],0)
