from unittest import TestCase
from tools.alley_pass import crossing,margin,GATE,HIGH,LOW,trial,PROFILES


class Alley(TestCase):
    def test_interpolate(self):
        self.assertEqual(crossing((GATE+1,1),(GATE-3,5)),2)
        self.assertEqual(crossing((GATE+1,1),(GATE,5)),5)
        self.assertIsNone(crossing((GATE,5),(GATE-3,6)))
        self.assertIsNone(crossing((GATE-1,5),(GATE+1,5)))

    def test_margin(self):
        for edge in (LOW,HIGH):
            self.assertEqual(margin(edge),0)
        self.assertLess(margin(LOW-1),0)
        self.assertLess(margin(HIGH+1),0)
        self.assertGreater(margin(-250),0)

    def test_approach_identical_until_command(self):
        a,b=[],[]
        baseline=trial("public",52,0,None,a)
        turned=trial("public",52,0,3,b)
        self.assertFalse(baseline["passed"])
        self.assertIsNone(baseline["gate"])
        self.assertTrue(turned["passed"])
        n=turned["hop"]+3
        self.assertEqual(turned["first"],n+1)
        self.assertEqual(a[:n],b[:n])
        self.assertNotEqual(a[n],b[n])
        self.assertFalse(any(act.right for act,s in b if s.tick>turned["landed"]))

    def test_delay_boundary(self):
        case=("single_jump_candidate",65,12)
        self.assertTrue(trial(*case,5)["passed"])
        r=trial(*case,6)
        self.assertFalse(r["passed"])
        self.assertEqual((r["blocked"],r["x"]),(190,651))

    def test_grounded_follow(self):
        for profile in PROFILES:
            t=[]
            r=trial(profile,60,3,0,t)
            self.assertTrue(r["passed"])
            self.assertEqual(r["end_tick"],r["gate"]+10)
            self.assertTrue(all(s.grounded and s.vel[0]<0 for _,s in t[-11:]))

    def test_reject_out_of_range(self):
        for d,k in ((51,0),(66,1),(60,-1),(60,True),(60,61)):
            with self.assertRaises(ValueError):
                trial("legacy",d,0,k)
