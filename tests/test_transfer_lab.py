from unittest import TestCase
from tools.transfer_lab import episode


class Timing(TestCase):
    def test_first_same_fourth_differs(self):
        rows=[episode(name,0,False,False) for name in ("once","every","two_seconds")]
        self.assertEqual(len(set(r["hop_1"] for r in rows)),1)
        self.assertEqual([r["boosts"] for r in rows],[1,4,2])
        self.assertEqual(len(set(r["hop_4"] for r in rows)),3)

    def test_slow_reentry(self):
        for name in ("once","two_seconds","three_seconds"):
            r=episode(name,12,False,False)
            self.assertEqual(r["stopped"],0)
            self.assertGreater(r["hop_4"],200)

    def test_baseline_control(self):
        r=episode("edge",12,False,False)
        self.assertEqual(r["hop_4"],0)
        self.assertEqual(r["boosts"],0)
