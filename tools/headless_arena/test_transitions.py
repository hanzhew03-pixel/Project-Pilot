import unittest
import tempfile
import json
from pathlib import Path
import numpy as np
from motion import Arena,CONFIG
from test_geometry import world
from curve import distance_at_speed


class Transitions(unittest.TestCase):
    def setUp(self):
        self.env=Arena(world(),mode='off')
        self.env.reset([0,0,0])

    def test_start_cap(self):
        e=self.env
        for j in range(1,10):
            e.step((1,0),sprint=True)
            v=min(260,2500*j/60)
            self.assertAlmostEqual(e.vel[0],v)
            self.assertAlmostEqual(e.feet[0],distance_at_speed(v,2500,144)+260*max(0,j/60-260/2500))
        self.assertIsNone(e.starting)

    def test_switch(self):
        e=self.env
        e.step((1,0),sprint=True)
        self.assertIsNotNone(e.starting)
        e.step()
        self.assertIsNone(e.starting)
        self.assertIsNotNone(e.braking)
        e.step((0,1),sprint=True)
        self.assertIsNone(e.braking)
        self.assertIsNone(e.starting)
        e.reset([0,0,0])
        e.step((1,0),sprint=True)
        e.step((1,0),sprint=True,crouch=True)
        self.assertIsNone(e.starting)
        self.assertTrue(e.crouched)
        self.assertAlmostEqual(e.half(True)[2],23.5)
        e.step((1,0),jump=True)
        self.assertFalse(e.crouched)
        self.assertGreater(e.vel[2],0)

    def test_step_collision(self):
        e=self.env
        e.reset([83.8,0,0])
        e.step((1,0),sprint=True)
        self.assertIsNone(e.starting)
        self.assertAlmostEqual(e.vel[0],0.)
        self.assertLessEqual(e.feet[0],84.01)

    def test_wall_exit(self):
        e=self.env
        e.reset([80,0,30])
        e.vel[:]=[0,180,40]
        e.step((0,1),wall_side=(1,0,0))
        self.assertGreater(e.wall_age,0.)
        vz=e.vel[2]
        e.step()
        self.assertAlmostEqual(e.vel[2],vz-10)
        self.assertEqual(e.wall_age,0.)

    def test_reload(self):
        e=self.env
        e.step((1,0),sprint=True)
        old=e.cfg
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.json'
            p.write_text(json.dumps(dict(old,start_hz=0)))
            with self.assertRaises(ValueError):e.reload(p)
        self.assertIs(old,e.cfg)
        self.assertIsNotNone(e.starting)
        e.reload(CONFIG.with_name('config_before_start.json'))
        self.assertIsNone(e.starting)
        self.assertEqual(e.half(True)[2],18)
        e.reload()
        self.assertEqual(e.half(True)[2],23.5)
