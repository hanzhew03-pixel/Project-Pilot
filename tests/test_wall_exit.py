from unittest import TestCase
from tools.wall_exit import run,follow


class Exit(TestCase):
    def setUp(self):
        self.t=[]
        self.r=run("single_jump_candidate",-1,-1,60,0,trace=self.t,assist=True)

    def test_second_impact(self):
        self.assertEqual(self.r["hits"],"111-y 189-x")
        self.assertGreater(self.t[187][1].speed,300)
        self.assertEqual(self.t[188][1].speed,0)
        for depth in (36,72,144):
            a=follow(self.r,self.t,depth)
            self.assertEqual((a["before_stopped"],a["stopped"]),(4,0))
            self.assertEqual(a["progress"],0)
            self.assertLess(a["lateral"],0)
            self.assertEqual(a["tick_delta"],0)

    def test_packet_on_impact_or_late(self):
        for delay in (4,5):
            r=follow(self.r,self.t,36,delay)
            self.assertEqual(r["issued"],185)
            self.assertEqual(r["intervention"],185+delay)
            self.assertEqual(r["stopped"],delay-4)
            self.assertGreater(r["after"],0)

    def test_packet_after_touchdown(self):
        r=follow(self.r,self.t,36,8)
        self.assertIsNone(r["intervention"])
        self.assertEqual(r["stopped"],4)
        self.assertEqual(r["after"],0)

    def test_no_input_on_diagonal(self):
        trace=[]
        control=run(scene="isolated",trace=trace)
        r=follow(control,trace,144)
        self.assertIsNone(r["issued"])
        self.assertEqual(r["after"],control["final"])

    def test_reference_validation(self):
        with self.assertRaises(ValueError):
            follow(self.r,self.t[:-1],36)
        with self.assertRaises(RuntimeError):
            follow(self.r,self.t[1:],36)
        with self.assertRaises(RuntimeError):
            follow(self.r,[(self.t[32][0],self.t[0][1])]+self.t[1:],36)

    def test_bounds(self):
        for d,k in ((0,0),(257,0),(True,0),(36,-1),(36,61),(36,1.)):
            with self.assertRaises(ValueError):
                follow(self.r,self.t,d,k)
