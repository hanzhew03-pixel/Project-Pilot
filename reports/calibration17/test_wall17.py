"""Run on a clean copy after applying all four isolated patches."""
import csv
import math
import unittest
from route17 import configure, HERE
from diagnose17 import arena
from entry17 import read, eligible, predict
from profile17 import cases, support, fit
import contact17


class Wall(unittest.TestCase):
    def test_first_step(self):
        a = [q for q in read() if eligible(q)]
        self.assertEqual(len(a),43)
        self.assertEqual(sum(q["vz"]<0 for q in a),5)
        for q in a:
            pred = predict(q["vz"], q["ms"]/1000, q["low"], "either")
            self.assertAlmostEqual(pred,q["next_vz"],delta=.01)

    def test_coefficients(self):
        new,old = cases()
        self.assertEqual(sum(support(rr) for i,rr in new),11)
        self.assertEqual(sum(support(rr) for i,rr in old),5)
        e = configure(arena(),"projection")
        params = fit([r for i,r in new[:8]],e.cfg)
        for key in (False,True):
            for a,b in zip(params[key], e.cfg["entry_trial"]["fast" if key else "slow"], strict=True):
                self.assertAlmostEqual(a,b,places=7)

    def test_validation(self):
        c = configure(arena(),"wall").cfg
        for invalid in [dict(fast=[0,0,0,0]), dict(max_age=.95), dict(slow=None),
                        dict(target_ratio=True), dict(entry_impulse=math.inf), dict(noise=0)]:
            with self.assertRaises(ValueError):
                contact17.validate(dict(c,entry_trial=dict(c["entry_trial"],**invalid)))

    def test_eligibility(self):
        c = configure(arena(),"wall").cfg
        for u,v,low,ok in [(330,-150,True,True),(345,-1,True,True),(329,-80,True,False),
                           (346,-80,True,False),(340,-151,True,False),(340,0,True,False),
                           (340,-80,False,False)]:
            self.assertEqual(contact17.advance(c,u,v,380,1/60,0,None,low) is not None,ok)

    def test_continuity(self):
        c = configure(arena(),"wall").cfg
        for sign in (1,-1):
            for v in (-80,-12):
                def start(dt):
                    return contact17.advance(c,sign*340,v,sign*380,dt,0,None,True)
                full = start(.2)
                a = start(.05)
                b = contact17.advance(c,a[2],a[3],sign*380,.15,.05,a[-1],False)
                for i in range(4):
                    self.assertAlmostEqual(full[i],b[i]+(a[i] if i<2 else 0))
                for u,target,age in ((a[2]+1,sign*380,.05),(a[2],0,.05),
                                      (a[2],sign*380,.1),(a[2],sign*684,.05)):
                    self.assertIsNone(contact17.advance(c,u,a[3],target,.1,age,a[-1],True))
                self.assertIsNone(start(.81))

    def test_projection_evidence(self):
        with (HERE/"projection17.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),60)
        for r in rows:
            self.assertAlmostEqual(80*float(r["forward"]),float(r["gain"]),delta=.01)

    def test_axis_impulse(self):
        for yaw in (70.,90.,98.,105.):
            components = []
            for mode in ("wall","projection"):
                e = configure(arena(),mode)
                e.reset([83.98,0,50],crouch=True)
                e.vel[:] = [0,340,-80]
                args = dict(wall_side=(1,0,0),view_pitch=0.,view_yaw=yaw)
                e.step((1,0),crouch=True,**args)
                self.assertEqual(isinstance(e._wall_sub,contact17.Contact),yaw != 105.)
                before = e.vel[1]
                e.step((1,0),jump=True,**args)
                self.assertIn("kick",e.events)
                self.assertIsNone(e._wall_sub)
                components.append(e.vel[0])
                if mode == "projection":
                    self.assertAlmostEqual(e.vel[1]-before,80*math.sin(math.radians(yaw)))
            self.assertAlmostEqual(*components)

    def test_pitch_and_reload(self):
        e = configure(arena(),"projection")
        for pitch in (0.,5.):
            e.reset([83.98,0,50],crouch=True)
            e.vel[:] = [0,340,-80]
            e.step((1,0),crouch=True,wall_side=(1,0,0),view_pitch=pitch,view_yaw=90.)
            self.assertEqual(isinstance(e._wall_sub,contact17.Contact),pitch==0.)
            configure(e,"projection")
            self.assertIsNone(e._wall_sub)


if __name__ == "__main__":
    unittest.main()
