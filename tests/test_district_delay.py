import unittest

from tools.district import race
from tools.district_delay import Channel, Keys, PATTERNS, run


class TimingTests(unittest.TestCase):
    def test_reordering_and_hold(self):
        q=Channel()
        a,b=Keys(w=True), Keys(a=True)
        q.send(0,6,a)
        self.assertEqual(q.read(0),Keys())
        q.send(3,1,b)
        self.assertEqual(q.read(3),Keys())
        self.assertEqual(q.read(4),b)
        self.assertEqual(q.read(6),b)
        self.assertEqual((q.skipped,q.applied),(1,1))

    def test_coincident_events(self):
        q=Channel()
        for t in (0,3,6):
            q.send(t,6-t,Keys(yaw=t/6))
        self.assertEqual(q.read(6),Keys(yaw=1))
        self.assertEqual((q.skipped,q.applied),(2,1))

    def test_invalid(self):
        for p in ((),(None,),(-1,),(1.,),(True,),(61,),(1,)*61):
            with self.assertRaises(ValueError):
                run("steps","public",False,p)

    def test_no_delay_equivalence(self):
        from tools.district import rolling
        reference = race("steps",policy=rolling)
        for predict in (False,True):
            a = run("steps","public",False,(0,),predict)
            for k in ("ticks","gates","end","applied"):
                self.assertEqual(a[k],reference[k])
            self.assertEqual(a["skipped"],0)

    def test_conservation(self):
        for pattern in PATTERNS.values():
            a = run("steps","legacy",True,pattern,True)
            self.assertEqual(a["issued"],a["applied"]+a["skipped"]+a["pending"])
            self.assertEqual(a,run("steps","legacy",True,pattern,True))
