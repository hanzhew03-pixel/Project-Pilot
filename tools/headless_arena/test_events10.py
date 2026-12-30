import unittest
import numpy as np
from motion import Arena
from test_geometry import world


class Events(unittest.TestCase):
    def setUp(self):
        self.e=Arena(world(),mode='off')
        self.e.reset([0,0,0])

    def test_time_within_step(self):
        e=self.e
        for on,expected,duration in [(1,'target',260/2500),(0,'stop',260/1500)]:
            events=[]
            for i in range(13):
                e.step((on,0),sprint=True)
                if e.ground_transition:
                    label,t=e.ground_transition
                    self.assertEqual(label,expected)
                    self.assertTrue(0<t<=1/60)
                    events.append(t+i/60)
            self.assertEqual(len(events),1)
            self.assertAlmostEqual(events[0],duration)

    def test_oblique(self):
        e=self.e
        e.reset([83,0,0])
        angle=np.radians(25)
        e.vel[:2]=260*np.array([np.cos(angle),np.sin(angle)])
        e.step((1,0),sprint=True,view_yaw=25)
        impact=e.last_impact
        self.assertAlmostEqual(impact['tangent'][0],0)
        self.assertAlmostEqual(impact['tangent'][1],260*np.sin(angle))
        self.assertGreater(e.vel[1],impact['tangent'][1])
        self.assertIsNone(e.ground_transition)
        e.reset([0,0,0])
        self.assertIsNone(e.last_impact)
        self.assertGreater(impact['approach'][0],200)

    def test_oblique_50_and_60_first_contact_boost_and_sustained_glide(self):
        # Verify verified tangent_scale=1.066 applies on first contact across 50/60/65 deg
        # (matching oblique15_0 212.45 and oblique15_2 240.18 HU/s), capped at sprint=260,
        # while sustained wall glide still converges to sprint=260 HU/s.
        for deg, expected_first in ((50.0, 260.0 * np.sin(np.radians(50.0)) * 1.066),
                                    (60.0, 260.0 * np.sin(np.radians(60.0)) * 1.066),
                                    (65.0, min(260.0, 260.0 * np.sin(np.radians(65.0)) * 1.066))):
            e = Arena(world(), mode='off')
            e.reset([83.0, 0.0, 0.0])
            rad = np.radians(deg)
            e.vel[:2] = 260.0 * np.array([np.cos(rad), np.sin(rad)])
            e.step((1, 0), sprint=True, view_yaw=deg)
            with self.subTest(deg=deg):
                self.assertIn('impact', e.events)
                self.assertAlmostEqual(e.vel[1], expected_first, places=6)
                self.assertLessEqual(e.vel[1], 260.0 + 1e-9)
                # Sustained push along wall still reaches 260.0 HU/s cleanly.
                e.step((1, 0), sprint=True, view_yaw=deg)
                self.assertAlmostEqual(e.vel[1], 260.0, places=6)


    def test_interrupted_acceleration(self):
        e=self.e
        e.reset([70,0,0])
        for _ in range(7):
            e.step((1,0),sprint=True)
            self.assertIsNone(e.ground_transition)
        self.assertIsNotNone(e.last_impact)

    def test_reset_clears_event(self):
        e=self.e
        for _ in range(7):
            e.step((1,0),sprint=True)
        self.assertEqual(e.ground_transition[0],'target')
        e.reset([0,0,0])
        self.assertIsNone(e.ground_transition)


    def test_rejump_during_stim(self):
        for stimulated in (False,True):
            e=self.e
            e.reset([0,0,.01],True)
            e.vel[:]=[0,489.41,0]
            e.after_kick=e.land_slide=True
            e.air_age=1.
            e.step(crouch=True,tactical=stimulated)
            v=e.vel[1]
            self.assertGreaterEqual(v,470)
            e.step(crouch=True,jump=True)
            self.assertAlmostEqual(v-e.vel[1],12)
            self.assertFalse(e.after_kick)
