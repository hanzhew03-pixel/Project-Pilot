import unittest
from tools.speed_trend import samples, compare


def rows(session="a", dt=.11):
    return [dict(session=session, time_s=i*dt, velocity=[0,v,0],
                 grounded=True,wall_running=False,jump_pressed=None,
                 forward=1,right=0) for i,v in enumerate(([220]*6+[400]*6)*6)]


class TestTrend(unittest.TestCase):
    def test_gap(self):
        r=rows()
        self.assertEqual(len(list(samples(r))),68)
        r[2]["time_s"] += .05
        self.assertLess(len(list(samples(r))),68)

    def test_future_only_changes_label(self):
        r=rows()
        x,y=next(samples(r))
        self.assertEqual(y,1)
        for v,k in [(120,0),(320,2)]:
            for row in r[2:5]:
                row["velocity"][1]=v
            self.assertEqual(next(samples(r)),(x,k))

    def test_compare(self):
        with self.assertRaises(ValueError):
            compare(rows(),rows())
        report=compare(rows(),rows("b",.1))
        self.assertEqual(report["scores"]["constant_hold"]["recall"],[0,1,0])
        self.assertEqual(report["test_pairs"],68)
