import unittest
from motion import Arena,CONFIG
from test_geometry import world
import tactical8

class StimTest(unittest.TestCase):
    def setUp(self):
        self.e=e=Arena(world(),mode='off')
        p=CONFIG.with_name('stim_candidate8.json')
        if p.exists():e.reload(p)
        e.reset([0,0,.01])
        self.c=e.cfg['combat_tactical']
    def test_clock(self):
        s=self.e.tactical
        dt=1/60
        for i in range(1285):
            active=s.step(self.c,i in (0,100,1284),dt)
            if i<1284:
                self.assertEqual(active,i<186)
                self.assertEqual(s.heal_tick(self.c,6),12 if i<180 else 6)
            self.assertEqual(s.triggered,i in (0,1284))
    def test_reload_reset(self):
        e=self.e
        e.step(tactical=True)
        e.reset([0,0,0])
        self.assertIsNone(e.tactical.age)
    def test_independent(self):
        e=self.e
        for i in range(18):e.step((0,1),sprint=True,tactical=i==10)
        self.assertAlmostEqual(e.vel[1],468)
        e.reset([0,0,100])
        e.vel[1]=260
        e.step(tactical=True)
        self.assertAlmostEqual(e.vel[1],260)
    def test_control(self):
        e=self.e
        for i in range(20):e.step((0,1),sprint=True)
        self.assertAlmostEqual(e.vel[1],260)
        with self.assertRaises(ValueError):e.step(tactical=1)
        for val in [None,{},dict(self.c,ready_time=1),dict(self.c,regen_ratio=float('nan'))]:
            with self.assertRaises(ValueError):tactical8.validate(dict(e.cfg,combat_tactical=val))
