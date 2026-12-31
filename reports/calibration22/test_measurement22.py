"""Edge checks for derived measurements. Never launch a game."""
import unittest
from dataclasses import replace
from test_compare22 import trajectory
from compare22 import l
from observation22 import paired,vertical_crossing


def double():
    def frame(i,z,v,events=(),floor=False):
        return l.gx.TraceSample(t=.1*i,pos=(0.,0.,z),vel=(0.,0.,v),
                                grounded=floor,events=events)
    return [frame(0,0,0,floor=True),frame(1,25,240,('jump',)),
            frame(2,46,180),frame(3,61,120),
            frame(4,84,270,('double',)),frame(5,108,190),
            frame(6,125,150),frame(7,137,90),frame(8,144,30),
            frame(9,145,-30),frame(10,0,0,floor=True)]


class Measurement(unittest.TestCase):
    def test_symmetric(self):
        a,b=trajectory(7.),trajectory(9.)
        x,y,mode=paired('freefall',a,b)
        self.assertEqual(mode,'bracketed')
        self.assertEqual(paired('freefall',b,a),(y,x,mode))
        self.assertEqual(a[-1].t,.2)
        self.assertLess(x.record['duration'],.2)

    def test_no_extrapolation(self):
        a,b=trajectory(5.),trajectory(7.)
        x,y,mode=paired('freefall',a,b)
        self.assertEqual(mode,'original_pair')
        self.assertEqual(x.record['duration'],y.record['duration'])
        self.assertIsNone(vertical_crossing(a))
        with self.assertRaises(ValueError):
            paired('freefall',a,b[:-1])

    def test_outlier(self):
        a=double()
        x,y,mode=paired('double_jump',a,a)
        self.assertEqual(mode,'median_slope')
        self.assertAlmostEqual(x.record['second_impulse'],210.)
        baseline=l.gx.extract_double_jump(a)
        self.assertAlmostEqual(baseline.record['second_impulse'],230.)
        self.assertEqual(x.direction,baseline.direction)
        for field in ('duration','apex','events'):
            self.assertEqual(x.record[field],baseline.record[field])

    def test_extra_event_or_second_rise(self):
        a=double()
        for item in (replace(a[6],events=('impact',)), replace(a[6],vel=(0.,0.,230.))):
            b=a.copy()
            b[6]=item
            x,y,mode=paired('double_jump',a,b)
            self.assertEqual(mode,'original_pair')
            self.assertEqual(x,l.gx.extract_double_jump(a))

    def test_duplicate_timestamp(self):
        a=double()
        a[6]=replace(a[6],t=a[5].t)
        with self.assertRaises(ValueError):
            paired('double_jump',a,a)


if __name__=='__main__':
    unittest.main()
