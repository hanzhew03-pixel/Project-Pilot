import json
from math import sqrt
import unittest
from tools.control_history import checked,drop_test,evaluate,fall,PROFILES
from tools.pilot_sim import HZ


def control(ledge=False,patch=None):
    for i in range(39):
        flying=ledge and 12<=i<18
        jumping=29<=i<38
        t=(i-11)*.105
        base=-132 if ledge and i>=18 else 0
        z,v=base,0
        if flying:
            z,v=-4-300*t*t,-600*t
        if jumping:
            j=(i-28)*.105
            z,v=base+298*j-300*j*j,298-600*j
        sample=dict(version=1,session="test",source="server",map="mp_angel_city",
                    seq=i,time_s=100+i*.105,grounded=not (flying or jumping),wall_running=False,
                    position=[260*t if flying else 0,0,z],velocity=[260 if flying else 0,0,v],
                    jump_pressed=i==29,forward=int(11<=i<=14),right=0)
        yield json.dumps(sample | (patch or {}).get(i,{}))
    raise AssertionError("read past required prefix")


def batch():
    return [checked(control(ledge),ledge) for ledge in (True,False,False,False)]


class ControlHistory(unittest.TestCase):
    def test_reconstruct(self):
        r=evaluate(batch())
        f=r["one_ledge"]
        self.assertAlmostEqual(f["gravity"],600)
        self.assertAlmostEqual(f["height"],128)
        self.assertAlmostEqual(f["offset"],-4)
        self.assertAlmostEqual(f["max_coast_gap_ms"],0)
        self.assertAlmostEqual(r["jumps"]["launch_speed"][1],298)
        self.assertFalse(r["training_allowed"] or r["independent"])

    def test_zero_and_partial_step_contact(self):
        for name,p in PROFILES.items():
            for ticks in (12,12.5,40):
                h=.5*p.gravity*(ticks/HZ)**2
                r=drop_test(p,h)
                self.assertAlmostEqual(r["duration"],ticks/HZ)
                self.assertAlmostEqual(r["impact"],sqrt(2*p.gravity*h))
                self.assertEqual(r["contact_tick"],13 if ticks==12.5 else ticks)

    def test_bad_pattern(self):
        for i,patch in ((12,dict(grounded=False)),(10,dict(forward=1)),
                        (30,dict(position=[1,0,50])),(29,dict(jump_pressed=False))):
            with self.assertRaises(ValueError):
                checked(control(patch={i:patch}),False)
        with self.assertRaises(ValueError):
            checked([],False)

    def test_bad_arc(self):
        for data in ([],[(-1,-1)]*6,[(-i,-i) for i in range(6)],
                     [(-i*.01,-i) for i in range(1,7)]):
            with self.assertRaises(ValueError):
                fall(data)

    def test_bad_coast(self):
        rows=batch()
        rows[0][16]["velocity"][0]=200
        with self.assertRaises(ValueError):
            evaluate(rows)
        with self.assertRaises(ValueError):
            evaluate(rows[:3])
