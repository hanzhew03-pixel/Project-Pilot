import unittest
from dataclasses import replace
import math
from compare22 import l, refine, crossing
from precheck22 import report


def sample(t,z,vz,ground=False):
    return l.gx.TraceSample(t=t,pos=(0.,0.,z),vel=(0.,0.,vz),grounded=ground)


def trajectory(floor):
    return [sample(0.,20.,-10.),sample(.1,16.,-70.),sample(.2,floor,0.,True)]


class TestWindows(unittest.TestCase):
    def test_independent_roots(self):
        a,b=trajectory(8.),trajectory(10.)
        x,y,valid=refine(a,b)
        self.assertTrue(valid)
        for original,result in ((a,x),(b,y)):
            t=result[-1].t
            self.assertAlmostEqual(20.-10*t-300*t*t,original[-1].pos[2])
            self.assertTrue(.1<t<.2)
            self.assertEqual(original[-1].t,.2)
        self.assertLess(y[-1].t,x[-1].t)

    def test_outside_bracket(self):
        for a,b in ((trajectory(1.),trajectory(7.)),(trajectory(7.),trajectory(1.))):
            x,y,valid=refine(a,b)
            self.assertFalse(valid)
            self.assertIs(x,a)
            self.assertIs(y,b)

    def test_exact_endpoint(self):
        self.assertAlmostEqual(crossing(trajectory(6.)),.2)

    def test_reject_missing_or_nonballistic(self):
        a=trajectory(8.)
        self.assertIsNone(crossing(a[:-1]))
        for new in [replace(a[1],vel=(0.,0.,0.)),replace(a[1],wall_normal=(1.,0.,0.)),
                    replace(a[1],t=0.)]:
            self.assertIsNone(crossing([a[0],new,a[2]]))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            report({})


if __name__=='__main__':
    unittest.main()
