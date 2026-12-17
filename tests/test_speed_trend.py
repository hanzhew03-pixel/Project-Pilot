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

    def test_drop_requires_more_than_thirteen_units(self):
        # Future speed is nonnegative. A stop at v <= 13 cannot be a drop.
        for v, label in [(0, 1), (1, 1), (13, 1), (13.001, 0), (260, 0)]:
            with self.subTest(speed=v):
                trace = rows()
                trace[1]["velocity"][1] = v
                for row in trace[2:5]:
                    row["velocity"][1] = 0
                self.assertEqual(next(samples(trace))[1], label)

    def test_compare(self):
        with self.assertRaises(ValueError):
            compare(rows(),rows())
        report=compare(rows(),rows("b",.1))
        self.assertEqual(report["scores"]["constant_hold"]["recall"],[0,1,0])
        self.assertEqual(report["test_pairs"],68)

    def test_balance_and_precision(self):
        from tools.speed_trend import fit, assess
        data = [([1.,-1.],0), ([1.,0.],1), ([1.,1.],2)]
        skew = data + [data[1]] * 20
        w = fit(skew,2,balanced=True)
        for left,right in zip(w,fit(data,2)):
            for x,y in zip(left,right):
                self.assertAlmostEqual(x,y)
        self.assertEqual(assess(data,w)["recall"], [1.,1.,1.])
        self.assertEqual(assess(data,[[0.],[1.],[0.]])["precision"],
                         [None,1/3,None])
        with self.assertRaises(ValueError):
            fit(data[:2],2,balanced=True)

    def test_training_metrics_independent_of_test(self):
        a = rows()
        b = rows("b")
        before = compare(a,b)
        for row in b:
            row["velocity"][1] = 200
        after = compare(a,b)
        self.assertEqual(before["training_scores"],after["training_scores"])
        self.assertIsNone(after["scores"]["balanced_context"]["balanced_accuracy"])
