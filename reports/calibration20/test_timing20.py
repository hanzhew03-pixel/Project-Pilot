import unittest
from types import SimpleNamespace
from timing20 import flight, stop_interval, separation


def sample(t,v,ground=True,event=()):
    return SimpleNamespace(t=t,vel=(v,0.,v),grounded=ground,wall_normal=None,events=event)


class Boundaries(unittest.TestCase):
    def test_stop(self):
        self.assertEqual(stop_interval([sample(0,50),sample(.1,1),sample(.2,0)]),(.1,.2))
        self.assertAlmostEqual(separation((.10,.15),(.16,.3)),.01)
        self.assertEqual(separation((.10,.17),(.16,.3)),0.)
        self.assertEqual(separation((.1,.2),(.2,.3)),0.)

    def test_reject(self):
        for trace in ([], [sample(0,0)], [sample(0,1),sample(.1,1)],
                      [sample(0,1),sample(0,0)], [sample(0,1),sample(.1,0,False)]):
            with self.assertRaises(ValueError):
                stop_interval(trace)

    def test_ballistic(self):
        tr=[sample(0,10,False)]+[sample(i*.1,300-60*i,False,('double',) if i==1 else ())
                                 for i in range(1,7)]+[sample(.7,0)]
        result=flight(tr,'double')
        self.assertAlmostEqual(result['median_g'],600.)
        self.assertAlmostEqual(result['alternative'],290.)
        tr[2].vel=(0.,0.,165.)
        self.assertNotAlmostEqual(flight(tr,'double')['local'],290.)
        self.assertAlmostEqual(flight(tr,'double')['alternative'],290.)
        for bad in (tr[:-1],tr[:4]+tr[-1:]):
            with self.assertRaises(ValueError):
                flight(bad,'double')
        tr[3].events=('kick',)
        with self.assertRaises(ValueError):
            flight(tr,'double')


if __name__=='__main__':
    unittest.main()
