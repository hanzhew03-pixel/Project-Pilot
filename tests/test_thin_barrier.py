"""Analytic contact cases independent of game files or trajectory samples."""
from itertools import product,permutations
from unittest import TestCase
from tools.pilot_sim import _expanded,_move,_blocked,STANDING,CROUCHED,HZ


def sweep(boxes,start,delta,height=STANDING):
    hulls=tuple(_expanded(boxes,height))
    velocity=tuple(d*HZ for d in delta)
    return _move(start,delta,velocity,hulls)


class Barrier(TestCase):
    def test_cross_thin_partition_in_one_segment(self):
        # Include exaggerated displacements to distinguish a sweep from endpoint testing.
        for width,sign,height,axis,step in product((.001,.25,2),(-1,1),(STANDING,CROUCHED),
                                                    (0,1),(4.,7.,64.)):
            def vec(n,t,z):
                return (n,t,z) if not axis else (t,n,z)
            box=(vec(0,-100,0),vec(width,100,90))
            face=-12 if sign==1 else width+12
            start=vec(face-sign*3,0,1)
            end,v=sweep([box],start,vec(sign*step,2,0),height)
            self.assertEqual(end,vec(face,2,1))
            self.assertEqual(v,vec(0,2*HZ,0))
            self.assertFalse(_blocked(end,tuple(_expanded([box],height))))

    def test_flush_parallel_and_inward(self):
        wall=((0,-100,0),(.001,100,100))
        for d in (-1,0,1):
            pos,v=sweep([wall],(-12,0,0),(d,3,0))
            self.assertEqual(pos,(-12+min(d,0),3,0))
            self.assertEqual(v,(min(d,0)*HZ,3*HZ,0))

    def test_just_clear_at_crouch_height(self):
        for z in (35.999,36.,36.001):
            box=((0,-100,z),(.001,100,80))
            for height in (STANDING,CROUCHED):
                pos,v=sweep([box],(-15,0,0),(6,0,0),height)
                self.assertEqual(pos[0],-12 if z<height else -9)
                self.assertEqual(v[0],0 if z<height else 6*HZ)

    def test_entry_exactly_at_end(self):
        wall=((0,-100,0),(.001,100,100))
        for d in (2.999,3.,3.001):
            pos,v=sweep([wall],(-15,0,0),(d,0,0))
            self.assertEqual(pos[0],min(-12,-15+d))
            self.assertEqual(v[0],0 if d>=3 else d*HZ)

    def test_floor_corner_order_independent(self):
        blocks=[((0,-100,0),(.001,100,80)),((-100,0,0),(100,.001,80)),
                ((-100,-100,-.001),(100,100,0))]
        for order in permutations(blocks):
            for start in ((-15,-15,3),(-13,-14,3),(-15,-14,1)):
                pos,v=sweep(order,start,(6,6,-6))
                self.assertEqual(pos,(-12,-12,0))
                self.assertEqual(v,(0,0,0))
