import unittest
from types import SimpleNamespace
from wall_clock20 import analyze, segment


def point(t, x, seq=0):
    return SimpleNamespace(t=t, pos=(x,0.,-x/2), vel=(100.,0.,-50.), seq=seq,
                           wall_running=True, kind='axis', fwd=0.)


class WallClock(unittest.TestCase):
    def test_uniform_and_offset(self):
        a = point(0.,0.)
        self.assertAlmostEqual(segment(a,point(.1,10.))['horizontal_offset'],0.)
        d = segment(a,point(.1,12.))
        self.assertAlmostEqual(d['horizontal_offset'],.02)
        self.assertAlmostEqual(d['vertical_residual'],-1.)
        self.assertAlmostEqual(d['vertical_after'],0.)

    def test_coincident(self):
        v = dict(frames=[point(i/10,10*i,i) for i in range(3)],events=[point(.2,20.)])
        d = analyze(v)
        self.assertTrue(d['same_time'])
        self.assertAlmostEqual(d['axis']['dt'],.1)
        v['events']=[]
        self.assertIsNone(analyze(v))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            segment(point(0.,0.),point(0.,5.))
        v = dict(frames=[point(0.,0.,1),point(.1,10.,3)],events=[point(.2,20.)])
        self.assertIsNone(analyze(v))


if __name__=='__main__':
    unittest.main()
