from collections import Counter
import unittest
from design16 import proposal,lower95
from rejump16 import l,boundaries


class Tests(unittest.TestCase):
    def test_design(self):
        schedule=proposal()
        self.assertEqual(len(schedule),48)
        self.assertEqual(set(Counter(schedule).values()),{12})
        for j in range(0,len(schedule),4):
            self.assertEqual(len(set(schedule[j:j+4])),4)
        self.assertLess(lower95(12,12),.9)
        self.assertLess(lower95(28,28),.9)
        self.assertGreater(lower95(29,29),.9)
        self.assertGreater(lower95(47,48),.9)
        self.assertLess(lower95(46,48),.9)

    def test_opposite_callback_semantics(self):
        def sample(t,v,vz,ground=False,ev=()):
            return l.gx.TraceSample(t,(0.,0.,0.),(0.,v,vz),grounded=ground,events=ev)
        common=[sample(0,490,230,False,("kick",)),sample(.9,490,-300,True,("ground",))]
        real=common+[sample(1,480,0,False,("jump",)),sample(1.07,468,220)]
        sim=common+[sample(1,480,0,True),sample(1.016,468,260,False,("jump",))]
        self.assertEqual(boundaries(real,False)[:3],(480,468,12))
        self.assertEqual(boundaries(sim,True)[:3],(480,468,12))
        for seq,model in ((real[:-1],False),(sim[:-1],True),(real[1:],False),
                          (sim[:1]+sim[-1:],True),(real,True),(sim,False)):
            with self.assertRaises(ValueError):
                boundaries(seq,model)
