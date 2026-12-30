import json,tempfile,unittest
from pathlib import Path
from motion import Arena,CONFIG
from test_geometry import world

class Grace(unittest.TestCase):
    def setUp(self):
        e=self.e=Arena(world(),CONFIG,mode='off')
        e.reset([83.96,0.,75.])
        e.vel[:]=[0,374.,-60.]
        e.wall_age=e.cfg['wall_limit']-1/60
        self.drive()
        self.assertIn('wall',e.events)
    def drive(self,jump=False,offset=None):
        self.e.step((1,0),sprint=True,view_yaw=100.,view_pitch=0,
                    wall_side=(1,0,0),jump=jump,jump_offset=offset)
    def test_timeout(self):
        self.drive()
        self.assertEqual(self.e.events,('wall_detach',))
        self.assertAlmostEqual(self.e.vel[0],-70.)
        self.assertIsNone(self.e.wall_normal)
        self.drive()
        self.assertAlmostEqual(self.e.vel[0],-70.)
        self.assertNotIn('wall',self.e.events)
    def test_same_step(self):
        self.drive(True)
        self.assertEqual(self.e.events,('wall_detach','kick'))
        self.assertAlmostEqual(self.e.vel[0],-275.)
        self.assertAlmostEqual(self.e.vel[2],220.)
        self.drive(True)
        self.assertNotIn('kick',self.e.events)
        self.assertNotIn('double',self.e.events)
    def test_pre_step(self):
        self.drive(True,-.001)
        self.assertNotIn('wall_detach',self.e.events)
        self.assertIn('kick',self.e.events)
        self.assertAlmostEqual(self.e.vel[0],-205.)
    def test_delayed(self):
        for i in range(9):self.drive()
        self.drive(True)
        self.assertEqual(self.e.events,('kick',))
        self.assertAlmostEqual(self.e.vel[2],170.5)
        self.assertTrue(self.e.double_available)
        self.drive()
        self.drive(True)
        self.assertEqual(self.e.events,('double',))
    def test_exact_boundary(self):
        for i in range(12):self.drive()
        self.drive(True)
        self.assertEqual(self.e.events,('double',))
        self.assertAlmostEqual(self.e.vel[2],290.)
    def test_just_inside(self):
        for i in range(12):self.drive()
        self.drive(True,-.001)
        self.assertEqual(self.e.events,('kick',))
    def test_reset(self):
        self.drive()
        self.e.reset([83.96,0.,75.])
        self.assertIsNone(self.e.detach_state)
    def test_invalid_reload(self):
        self.drive()
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'bad.json'
            c=json.loads(CONFIG.read_bytes())
            c['wall_detach']['window']=0
            p.write_text(json.dumps(c))
            with self.assertRaises(ValueError):self.e.reload(p)
            self.assertIsNotNone(self.e.detach_state)
        self.e.reload(CONFIG)
        self.assertIsNone(self.e.detach_state)
