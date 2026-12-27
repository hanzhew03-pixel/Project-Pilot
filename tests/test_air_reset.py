from unittest import TestCase
from tools.air_reset import infer,analyze


def flight():
    rows=[]
    for i in range(10):
        t=(i-4)*.1-.04
        v=-275 if i<5 else 240
        rows.append(dict(position=[300*t,0,20+v*t-300*t*t],velocity=[300,0,v-600*t],
                         jump_pressed=i==5,time_s=t+20,grounded=False,wall_running=False))
    return rows


class Reset(TestCase):
    def test_instant_on_boundaries(self):
        for h in (0,.01,.1):
            u=-200
            v=240-600*(.1-h)
            z=u*h-300*h*h+240*(.1-h)-300*(.1-h)**2
            r=infer(u,v,z,.1)
            self.assertAlmostEqual(r["reset"],240)
            self.assertAlmostEqual(r["impulse"],440+600*h)
            self.assertAlmostEqual(r["before"],h)

    def test_reconstruct(self):
        r=analyze(flight())
        self.assertAlmostEqual(r["nominal"]["reset"],240)
        self.assertAlmostEqual(r["nominal"]["impulse"],515)
        self.assertAlmostEqual(r["proxy_reset"],240)
        self.assertLess(r["max_reset_if_edge_at_start"],340)
        self.assertFalse(r["independent"] or r["training_allowed"])

    def test_reject_ambiguous(self):
        for i,change in ((4,dict(grounded=True)),(5,dict(wall_running=True)),
                         (3,dict(jump_pressed=True)),(6,dict(velocity=[0,0,0])),
                         (5,dict(velocity=[0,0,204])),(5,dict(jump_pressed=False))):
            rows=flight()
            rows[i].update(change)
            with self.assertRaises(ValueError):
                analyze(rows)

    def test_impossible(self):
        for dt,dz in ((0,0),(.1,-500),(.1,500),(.1,float("nan"))):
            with self.assertRaises(ValueError):
                infer(-200,100,dz,dt)
        with self.assertRaises(ValueError):
            infer(100,40,0,.1)
