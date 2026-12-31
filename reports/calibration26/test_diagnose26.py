import unittest
from dataclasses import replace
from diagnose26 import l,ground,falling


def frame(t,x,v):
    return l.gx.TraceSample(t=t,pos=(x,0.,0.),vel=(v,0.,0.),grounded=True)


def fall():
    return [l.gx.TraceSample(t=t,pos=(0.,0.,40.-10*t-300*t*t),vel=(0.,0.,-10-600*t),grounded=False)
            for t in (0.,.1,.2,.3)]+[frame(.4,0.,0.)]


class WindowTests(unittest.TestCase):
    def test_plateau(self):
        a=[frame(0,0,0),frame(1,75,100),frame(2,175,100)]
        self.assertAlmostEqual(ground(a,'sprint')[0],.495)
        self.assertIsNone(ground(a[:2],'sprint')[0])
        self.assertIsNone(ground([frame(0,0,0),frame(1,25,100),a[2]],'sprint')[0])

    def test_stop(self):
        for dx in (25.,50.):
            self.assertAlmostEqual(ground([frame(0,0,100),frame(1,dx,0)],'brake')[0],dx/50*.99999)
        with self.assertRaises(ValueError):
            frame(1,float('nan'),0)
        for dx in (-10.,0.,51.):
            self.assertIsNone(ground([frame(0,0,100),frame(1,dx,0)],'brake')[0])
        self.assertIsNone(ground([frame(0,0,100),frame(0,10,0)],'brake')[0])

    def test_freefall(self):
        a=fall()
        for robust in (False,True):
            self.assertEqual(falling(a,robust)[1],'ok')
            self.assertEqual(a[-1].t,.4)
            self.assertEqual(falling(a[:-1]+[replace(a[-1],t=.31)],robust)[1],'outside')
            self.assertEqual(falling(a[:-1]+[replace(a[-1],t=.3)],robust)[1],'invalid')
            self.assertEqual(falling(a[:-1]+[frame(.4,1,0)],robust)[1],'drift')
        self.assertEqual(falling(a[1:],True)[1],'short')
        self.assertEqual(falling([a[0],replace(a[1],vel=(0,0,1)),*a[2:]],True)[1],'invalid')


if __name__=='__main__':
    unittest.main()
