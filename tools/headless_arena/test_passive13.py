import numpy as np
import math,json,tempfile,unittest
from pathlib import Path
from motion import Arena,CONFIG
from test_geometry import world

class Camera(unittest.TestCase):
    def setUp(self):
        e=self.e=Arena(world(),mode='off')
        e.reset([83.96,0.,75.])
        e.vel[:]=[0,230,10]
        e.wall_normal=np.array([-1.,0.,0.])
        e.wall_age=.8

    def test_reflect(self):
        e=self.e
        yaw=e.passive_wall_yaw(64.)
        self.assertGreater(yaw,90)
        self.assertLess(yaw,101)
        e.vel[1]*=-1
        self.assertAlmostEqual(e.passive_wall_yaw(-64.),-yaw)

    def test_wrap(self):
        e=self.e
        self.assertAlmostEqual(e.passive_wall_yaw(424.)-360,e.passive_wall_yaw(64.))

    def test_boundaries(self):
        e=self.e
        self.assertEqual(e.passive_wall_yaw(49),49)
        self.assertGreater(e.passive_wall_yaw(50),50)
        self.assertEqual(e.passive_wall_yaw(91.),91.)
        for t in (0,e.cfg['wall_limit'],2.):
            e.wall_age=t
            self.assertEqual(e.passive_wall_yaw(64),64)

    def test_transfer(self):
        e=self.e
        e.turning=True
        self.assertEqual(e.passive_wall_yaw(64),64)
        e.turning=False
        e.wall_normal=None
        self.assertEqual(e.passive_wall_yaw(64),64)

    def test_invalid_angle(self):
        for x in (None,True,math.nan,math.inf):
            with self.assertRaises(ValueError):self.e.passive_wall_yaw(x)

    def test_optional_and_reload(self):
        e=self.e
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'cfg.json'
            cfg=json.loads(CONFIG.read_bytes())
            cfg.pop('wall_camera')
            f.write_text(json.dumps(cfg))
            e.reload(f)
            self.assertEqual(e.passive_wall_yaw(64),64)
            for bad in (None,{},dict(response_rate=-1,max_inward=40,outward_degrees=10),
                        dict(response_rate=6,max_inward=90,outward_degrees=10)):
                cfg['wall_camera']=bad
                f.write_text(json.dumps(cfg))
                with self.assertRaises(ValueError):e.reload(f)
                self.assertNotIn('wall_camera',e.cfg)
            e.reload(CONFIG)
            self.assertGreater(e.passive_wall_yaw(64.),90)
