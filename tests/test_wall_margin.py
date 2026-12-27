from unittest import TestCase
from tools.wall_margin import trial


class Margin(TestCase):
    def test_initial_contact_and_delay(self):
        args=("edge",1,1,1,210,0,260,1)
        self.assertEqual(trial(*args)["kick_area"],23/64)
        self.assertIsNone(trial(*args,guard=13)["kick_area"])
        r=trial(*args,guard=14)
        self.assertEqual(r["ticks"],15)
        self.assertEqual(r["exit"],"kick")
        self.assertGreaterEqual(r["kick_area"],.5)

    def test_no_invented_kick_after_loss(self):
        r=trial("edge",1,1,1,232.75,180,400,1,guard=24)
        self.assertEqual((r["ticks"],r["exit"]),(1,"lost"))
        self.assertIsNone(r["kick_area"])

    def test_guard_preserves_good_contact(self):
        for axis in (0,1):
            for side in (-1,1):
                args=("edge",axis,side,-1,100,0,260,7)
                a,b=[],[]
                direct=trial(*args,trace=a)
                guarded=trial(*args,trace=b,guard=12)
                self.assertEqual(a,b)
                self.assertEqual(guarded["kick_area"],1)
                self.assertEqual(direct["longest_half"],6)

    def test_bad_delay(self):
        for k in (-1,True,61):
            with self.assertRaises(ValueError):
                trial("edge",1,1,1,210,0,260,1,guard=k)
