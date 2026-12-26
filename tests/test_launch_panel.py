import unittest
from tools.launch_panel import starts,scene,matrix,schedule,test_pair as simulate
from tools.roof_channel import behind


class Launch(unittest.TestCase):
    def test_unique(self):
        self.assertEqual(len(starts(scene())),5)
        for extra,n in ((False,4050),(True,6120)):
            panel=list(matrix(extra))
            self.assertEqual(len(panel),n)
            self.assertEqual(len({c for _,c in panel}),n)

    def test_behind(self):
        for x,y,expected in [(1,0,False),(-1,0,True),(0,0,False),
                             (1e-14,1,True),(-1e-14,-1,True),(.01,1,False)]:
            self.assertEqual(behind(dict(goal=(x,y,1))),expected)

    def test_delays(self):
        self.assertEqual(schedule("random",1),schedule("random",1))
        self.assertNotEqual(schedule("random",1),schedule("random",2))
        with self.assertRaises(ValueError):
            schedule("invalid",1)

    def test_first_height(self):
        row=simulate((920,(("steps",True),"single_jump_candidate",10,-135,"burst")))
        self.assertEqual(row["aligned_height_error"],46)
        self.assertEqual(row["rear_height_error"],0)
        self.assertEqual(row["rear_lands"],1)
        self.assertEqual(row["rear_outcome"],"gate")

    def test_policy_selection(self):
        for offset in (-91,-90,-89,0,45,90,179):
            row=simulate((23,(("steps",True),"public",10,offset,"clump")))
            ref="pivot" if abs(offset)>=90 else "aligned"
            for k in ("ticks","outcome","lands","air","height_error","landing","support"):
                self.assertEqual(row["rear_"+k],row[ref+"_"+k])

    def test_no_early_pivot(self):
        row=simulate((419,(("switchback",False),"legacy",10,30,"random")))
        self.assertEqual((row["pivot_air"],row["rear_air"]),(1,0))
        self.assertEqual((row["pivot_ticks"],row["rear_ticks"]),(127,117))
