"""Wall timer integration with optional passive yaw and the 144 Hz solver."""
import math
import unittest
import numpy as np
from motion import Arena
from test_substep11 import _tall_wall_world, CANDIDATE
from substep11 import standing_air_lurch

class Bridge(unittest.TestCase):
    def setUp(self):
        self.e=Arena(_tall_wall_world(),CANDIDATE,mode="off")
        self.e.reset([83.9,0.,120.])
        self.e.vel[:]=[0.,300.,0.]
        self.drive()
        self.e.wall_age=self.e.cfg['wall_limit']-.005

    def drive(self,jump=False,offset=None):
        self.e.step((1,0),sprint=True,jump=jump,jump_offset=offset,
                    wall_side=(1,0,0),view_yaw=90.,view_pitch=0.)

    def test_split_time_position_and_velocity(self):
        self.drive()
        e=self.e
        tr=e.wall_transition
        self.assertEqual(tr['kind'],'limit')
        post=1./60-.005
        self.assertAlmostEqual(e.detach_state[0],post)
        self.assertAlmostEqual(e.feet[0],tr['contact_feet'][0]-70*post)
        self.assertAlmostEqual(e.vel[0],-70)
        self.assertAlmostEqual(e.feet[2],tr['contact_feet'][2]-72.5*post-300*post**2)
        self.assertAlmostEqual(e.vel[2],-72.5-600*post)
        self.assertIn('wall_detach',e.events)
        self.drive(True)
        self.assertIn('kick',e.events)
        self.assertAlmostEqual(e.vel[0],-275)
        self.assertTrue(e.double_available)

    def test_delayed_double(self):
        for i in range(13):self.drive()
        self.drive(True)
        self.assertEqual(self.e.events,('double',))
        self.assertFalse(self.e.double_available)

    def test_pre_timeout_edge(self):
        self.drive(True,.004)
        self.assertIn('kick',self.e.events)
        self.assertNotIn('wall_detach',self.e.events)

    def test_jump_after_fractional_timeout(self):
        for edge in (.005,.007):
            with self.subTest(edge=edge):
                self.setUp()
                self.drive(True,edge)
                e=self.e
                self.assertEqual(e.events,('wall_detach','kick'))
                self.assertIsNone(e.detach_state)
                self.assertTrue(e.double_available)
                self.assertAlmostEqual(e.vel[0],-275)
                self.assertAlmostEqual(e.vel[2],230-600*(1/60-edge))
                tr=e.wall_transition
                self.assertEqual(tr['kind'],'limit')
                self.assertAlmostEqual(tr['kick_time'],edge)
                self.assertAlmostEqual(e.feet[0],tr['contact_feet'][0]-70*(edge-.005)-275*(1/60-edge))
                self.drive(True)
                self.assertNotIn('kick',e.events)
                self.assertNotIn('double',e.events)

    def test_signed_projection(self):
        cfg=self.e.cfg
        def turn(y):return standing_air_lurch((260.,0.),(0.,y),cfg,.15)
        np.testing.assert_allclose(turn(1),[158.7,154.8])
        np.testing.assert_allclose(turn(-1),turn(1)*[1,-1])
        self.assertIsNone(standing_air_lurch((260.,0.),(1.,0.),cfg,.15))
        reverse=standing_air_lurch((260.,0.),(-1.,0.),cfg,.15)
        np.testing.assert_allclose(reverse,[260.-math.hypot(260.-158.7,154.8),0.],atol=1e-8)
        for a in (math.radians(179.999),math.radians(-179.999)):
            near=standing_air_lurch((260.,0.),(math.cos(a),math.sin(a)),cfg,.15)
            self.assertLess(np.linalg.norm(reverse-near),.01)
        for angle in (5,15,32,45):
            a=math.radians(angle)
            w=np.array([-math.sin(a),math.cos(a)])
            left=standing_air_lurch((260.,0.),w,cfg,.15)
            right=standing_air_lurch((260.,0.),w*[1,-1],cfg,.15)
            np.testing.assert_allclose(left,right*[1,-1])
