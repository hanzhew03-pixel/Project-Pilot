import math
import unittest
from clock27 import order
from phase27 import inferred
from rise27 import estimate
from split27 import terminal_span
from verify27 import verify


class Clock(unittest.TestCase):
    def test_ordinal(self):
        prefix='[SCRIPT SV] [info] PP_M90 '
        first=prefix+'F id trial 1 0.5 1'
        second=prefix+'A id trial 0.5 2'
        self.assertEqual([v[0] for v in order([first,second],'trial')],['F','A'])
        for rows in ([],[first,first],[second,first],[first,second+'0'],[first,first.replace(' 1 0.5 1',' 1 0.5 2')]):
            with self.assertRaises(ValueError):
                order(rows,'trial')

    def test_phase(self):
        self.assertEqual(inferred(0.,100.,100.,4.),(0.,0,100.))
        self.assertEqual(inferred(1.,144.,144.,4.),(0.,1,144.))
        for x in (math.nan,math.inf,-1.,10000.):
            with self.assertRaises(ValueError):
                inferred(x,100.,100.,4.)

    def test_last(self):
        for n in range(1,61):
            t=n/60
            h=terminal_span(t,144)
            self.assertTrue(0<h<=1/144+1e-12)
            self.assertAlmostEqual((t-h)*144,math.ceil(n*12/5)-1)
        self.assertAlmostEqual(terminal_span(.5,144),1/144)
        self.assertAlmostEqual(terminal_span(.5+1e-6,144),1e-6)
        for t in (math.nan,0.,-1.):
            with self.assertRaises(ValueError):
                terminal_span(t,144)

    def test_rise(self):
        a,s,k=220.,58.,5.6
        t=math.log((a+s)/(120+s))/k
        for extra in (0.,.02):
            b=(120+s)*math.exp(-4*extra)-s
            dz=(a-120)/k+(120-b)/4-s*(t+extra)
            self.assertAlmostEqual(estimate(a,b,dz,120,s,4),k)
        self.assertIsNone(estimate(90,60,2,120,s,4))

    def test_ledger(self):
        verify()


if __name__=='__main__':
    unittest.main()
