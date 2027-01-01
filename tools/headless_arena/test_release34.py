import unittest
import numpy as np
from motion import Arena
from test_substep11 import _tall_wall_world, CANDIDATE
from substep11 import wall_step_substep


class WallRelease(unittest.TestCase):
    def setUp(self):
        self.e=Arena(_tall_wall_world(),CANDIDATE,mode='off')
        self.e.reset([83.9,0.,120.])
        self.e.vel[:]=[0.,300.,0.]
        self.drive()

    def drive(self,edge=False,forward=1,jump=False):
        self.e.step((forward,0),sprint=bool(forward),jump=jump,
                    wall_side=(1,0,0),view_yaw=90.,view_pitch=0.,
                    wall_release_end=edge)

    def test_five_phases_and_no_extra_time(self):
        c=self.e.cfg
        dt=1/c['hz']
        native=1/c['wall_substep']['rate']
        for n in range(1,6):
            t=n*dt
            first=wall_step_substep(230.,80.,380.,t,c)
            v,w=first[2:4]
            opt=dict(wall_age=t,state=first[-1])
            a=wall_step_substep(v,w,380.,dt,c,release_at_end=True,**opt)
            # Independent reference sliced at the last native boundary.
            tail=(t+dt)-((12*(n+1)-1)//5)*native
            p=wall_step_substep(v,w,380.,dt-tail,c,**opt)
            q=wall_step_substep(p[2],p[3],0.,tail,c,wall_age=t+dt-tail,state=p[-1])
            np.testing.assert_allclose(a[:5],[p[0]+q[0],p[1]+q[1],q[2],q[3],dt],atol=1e-9)
            self.assertAlmostEqual(a[-1].rem,q[-1].rem)

    def test_no_double_release(self):
        self.drive(True)
        self.assertIn('wall_release',self.e.events)
        self.drive(forward=0)
        self.assertNotIn('wall_release',self.e.events)
        self.assertIsNone(self.e.wall_transition)

    def test_kick_precedence(self):
        self.drive(True,jump=True)
        self.assertIn('kick',self.e.events)
        self.assertNotIn('wall_release',self.e.events)

    def test_limit_precedence(self):
        c=self.e.cfg
        for gap in (1/60,.005):
            opts=dict(wall_age=c['wall_limit']-gap)
            args=(300.,-50.,380.,1/60,c)
            self.assertEqual(wall_step_substep(*args,**opts),
                             wall_step_substep(*args,**opts,release_at_end=True))

    def test_invalid_flag(self):
        with self.assertRaises(ValueError):
            self.drive(edge=1)
