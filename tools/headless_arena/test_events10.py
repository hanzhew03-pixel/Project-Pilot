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
