from unittest import TestCase
from tools.alley_link import link,steer,predict


class Link(TestCase):
    def test_steering(self):
        self.assertEqual(steer(-261,0),0)
        self.assertEqual(steer(-261,90),-1)
        self.assertEqual(steer(-261,-90),1)
        for n in (1,6,12):
            self.assertEqual(predict(-261,0,n,500),0)
            self.assertEqual(predict(-261,90,n,500),-1)
            self.assertEqual(predict(-261,-90,n,500),1)

    def test_no_turn(self):
        for mode in ("coast","jump"):
            r=link("public",52,0,mode=mode)
            self.assertFalse(r["passed"])
            self.assertEqual(r["x"],165)
            self.assertEqual(r["west"],0)
            self.assertIsNone(r["gate"])

    def test_gate_without_clearance(self):
        r=link("public",52,1,0,"feedback",6)
        self.assertIsNotNone(r["gate"])
        self.assertIsNone(r["loss"])
        self.assertLess(r["gap"],0)
        self.assertFalse(r["passed"])
        self.assertTrue(link("public",52,1,0,"predict",6)["passed"])

    def test_hold_interval_and_release(self):
        t=[]
        r=link("public",52,0,mode="predict",interval=6,trace=t)
        self.assertEqual(t[0][1].events,("slide_jump","jump"))
        self.assertEqual(sum(a.jump for a,s in t),1)
        self.assertEqual(r["hop"],r["start"]+1)
        self.assertLess(r["land"],r["gate"])
        for i in range(1,len(t)):
            a,s=t[i]
            if t[i-1][1].grounded:
                self.assertEqual(a.right,0)
            elif (i-1)%6:
                self.assertEqual(a.right,t[i-1][0].right)
        self.assertEqual(r["end"],r["gate"]+10)
        self.assertTrue(r["passed"])

    def test_drift_horizon_on_legacy(self):
        short=link("legacy",52,12,0,"predict",12)
        long=link("legacy",52,12,0,"long",12)
        self.assertTrue(short["passed"] and long["passed"])
        self.assertLess(short["gap"],.01)
        self.assertGreater(long["gap"],14)
        self.assertEqual(short["start"],long["start"])

    def test_reject_unqualified_approach(self):
        with self.assertRaises(ValueError):
            link("single_jump_candidate",65,12,6)

    def test_invalid_controller(self):
        for m,n in (("bad",2),("predict",True),("feedback",0),("feedback",13)):
            with self.assertRaises(ValueError):
                link("public",52,0,mode=m,interval=n)
