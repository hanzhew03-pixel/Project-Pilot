import unittest
import numpy as np
import substep11 as sub
from motion import Arena
from segments15 import advance
from test_substep11 import _tall_wall_world, CANDIDATE


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.e = Arena(_tall_wall_world(), CANDIDATE, mode="off")
        self.e.reset([83.9, 0., 120.])
        self.e.vel[:] = [0., 300., 0.]
        self.drive()
        self.e.wall_age = self.e.cfg["wall_limit"] - .005

    def drive(self, edge=None):
        return self.e.step((1,0), sprint=True, wall_side=(1,0,0),
                           view_yaw=90., view_pitch=0., jump=edge is not None,
                           jump_offset=edge)

    def test_expiry_path_hits_thin_obstacle_before_kick(self):
        old = self.e.geo.trace
        start = self.e.feet.copy()
        # A lip perpendicular to the wall only extends 0.02 units.
        def trace(p,d,h,mode):
            if d[1] > 0:
                t = (start[1]+.55-p[1])/d[1]
                if 0 < t <= 1 and p[0]+t*d[0] >= start[0]-.02:
                    return t,np.array([0.,-1.,0.])
            return old(p,d,h,mode)
        self.e.geo.trace=trace
        self.drive(.007)
        self.assertGreater(self.e.wall_transition["sweep_contacts"],0)
        self.assertTrue(self.e.wall_transition["interrupted_before_last_leg"])
        self.assertLessEqual(self.e.wall_transition["contact_feet"][1],start[1]+.55)
        self.assertEqual(self.e.wall_transition["contact_vel"][1],0.)
        self.assertLess(self.e.feet[0],start[0]-2)
        self.assertIn("kick",self.e.events)

    def test_corner(self):
        def trace(p,d):
            return min(((-p[i]/d[i],np.eye(3)[i]) for i in [0,1]
                        if d[i]<0 and 0 <= -p[i]/d[i] <= 1),
                       default=None,key=lambda h:h[0])
        p,v,n=advance([1,2,0],[([-3,-4,1],[-3,-4,1])],trace,.01)
        self.assertEqual(n,2)
        np.testing.assert_allclose(p,[.01,.01,1])
        np.testing.assert_allclose(v,[0,0,1])

    def test_invalid_fraction_and_normal(self):
        for hit in ((-1,[1,0,0]),(1.1,[1,0,0]),(.2,[0,2,0])):
            with self.assertRaises(ValueError):
                advance([0]*3,[([1]*3,[1]*3)],lambda *a:hit,0)

    def test_height_rule_carries_partial_steps(self):
        cfg=self.e.cfg
        cfg["wall_substep"]["height_rule"]="trapezoid"
        def run(parts):
            vt,vz,z,state,age=140.,226.,0.,None,0.
            for part in parts:
                _,dz,vt,vz,_,_,state=sub.wall_step_substep(
                    vt,vz,380.,part,cfg,level=cfg["level_wall"],state=state,wall_age=age)
                z+=dz
                age+=part
            return z,vt,vz
        np.testing.assert_allclose(run([.173]),run([.002,.003,.001,.167]),atol=1e-10,rtol=0)

    def test_early_floor_contact_before_delayed_kick_diagnostic_and_opt_in_cancel(self):
        # Floor just below feet hits during leg 0/1 before delayed kick at jump_offset=0.007.
        for cancel_flag in (False, True):
            e = Arena(_tall_wall_world(), CANDIDATE, mode="off")
            e.cfg["wall_detach"]["ground_cancels_kick"] = cancel_flag
            e.reset([83.9, 0.0, 120.0])
            e.vel[:] = [0.0, 300.0, 0.0]
            e.step((1, 0), sprint=True, wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0)
            e.vel[2] = -35.0
            e.wall_age = e.cfg["wall_limit"] - 0.005
            old = e.geo.trace
            floor_z = float(e.feet[2]) - 0.20  # > 4*skin (0.125) so airborne at step start, hit during leg 0/1!

            def floor_trace(p, d, h, mode):
                if d[2] < -1e-9:
                    bottom = p[2] - (h[2] + e.cfg["skin"])
                    t = (floor_z - bottom) / d[2]
                    if 0.0 <= t <= 1.0:
                        return t, np.array([0.0, 0.0, 1.0])
                return old(p, d, h, mode)

            e.geo.trace = floor_trace
            e.step((1, 0), sprint=True, wall_side=(1, 0, 0), view_yaw=90.0, view_pitch=0.0,
                   jump=True, jump_offset=0.007)
            with self.subTest(ground_cancels_kick=cancel_flag):
                self.assertTrue(e.wall_transition.get("interrupted_before_last_leg"))
                self.assertTrue(e.wall_transition.get("grounded_before_last_leg"))
                if cancel_flag:
                    self.assertNotIn("kick", e.events)
                    self.assertIn("jump", e.events)
                    self.assertTrue(e.wall_transition.get("kick_cancelled_by_ground"))
                    self.assertFalse(e.after_kick)
                    # Ground jump has no -205 outward kick velocity.
                    self.assertGreater(e.vel[0], -100.0)
                    self.assertGreater(e.vel[2], 250.0)
                else:
                    # Default preserves existing uncalibrated kick order while reporting floor hit.
                    self.assertIn("kick", e.events)
                    self.assertNotIn("kick_cancelled_by_ground", e.wall_transition)
