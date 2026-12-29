import json,tempfile,unittest
from pathlib import Path
import numpy as np
from geometry import Geometry,Grid,capsule_overlap,boxes,I
from motion import Arena,CONFIG


def world():
    g=Geometry.__new__(Geometry)
    g.tri=np.array([[[-500,-500,0],[500,-500,0],[0,500,0]],
                    [[100,-200,0],[100,200,0],[100,0,300]]],float)
    g.grid=Grid(g.tri)
    g.source_ids=np.arange(2)
    g.layers={'off':None}
    return g


class Collision(unittest.TestCase):
    def test_sweep(self):
        g=world()
        hit=g.trace([0,0,100],[0,0,-200],[12,12,32])
        self.assertAlmostEqual(hit[0],.34)
        np.testing.assert_allclose(hit[1],[0,0,1])
        self.assertIsNone(g.trace([0,0,30],[0,0,100]))
        self.assertIsNone(g.trace([490,490,30],[0,0,-100]))
        self.assertAlmostEqual(g.trace([0,0,50],[200,0,0],[12,12,32])[0],.44)

    def test_capsule(self):
        g=world()
        self.assertTrue(capsule_overlap(g,[0,0,0],12,64))
        self.assertFalse(capsule_overlap(g,[0,0,.1],12,64))
        self.assertTrue(capsule_overlap(g,[89,0,30],12,64))
        self.assertFalse(capsule_overlap(g,[87,0,30],12,64))
        self.assertFalse(capsule_overlap(g,[490,490,-30],12,64))

    def test_rotated_box(self):
        c=np.array([[0.,0.,0.]])
        h=np.array([[2.,1.,1.]])
        r=np.array([[[.8,.6,0],[-.6,.8,0],[0,0,1]]])
        t,_=boxes(c,h,r,np.array([4.,3.,0]),np.array([-8.,-6.,0]),np.zeros(3))
        self.assertAlmostEqual(t[0],.3)

    def test_layers_and_ties(self):
        g=world()
        c=np.array([[20.,0,50]])
        h=np.array([[1.,10.,10.]])
        g.layers['exclusive']=(np.array([98]),c,h,I[None],c-h,c+h)
        self.assertEqual(g.trace([0,0,50],[200,0,0],mode='exclusive')[3],98)
        self.assertEqual(g.trace([0,0,50],[200,0,0])[2],'tri')
        self.assertIsNone(g.trace([0,0,50],[200,0,0],layer_only=True))

    def test_reload_and_step(self):
        g=world()
        env=Arena(g,mode="off")
        env.reset([0,0,0])
        for _ in range(3):
            np.testing.assert_allclose(env.step()[0],0)
        with tempfile.TemporaryDirectory() as path:
            p=Path(path)/'cfg.json'
            cfg=json.loads(CONFIG.read_bytes())
            cfg.update(hull='candidate',jump=300,crouch=105,sv_friction=3)
            p.write_text(json.dumps(cfg))
            env.reload(p)
            self.assertIs(env.geo,g)
            self.assertEqual(env.half(True)[2],23.5)
            self.assertGreater(env.step(jump=True)[0][2],4)
            cfg['gravity']=-10
            p.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):
                env.reload(p)
            self.assertGreater(env.cfg['gravity'],0)

    def test_blocked_resize(self):
        env=Arena(world(),mode="off")
        env.cfg["hull"]="legacy"
        env.reset([86,0,0])
        with tempfile.TemporaryDirectory() as path:
            cfg=dict(env.cfg,hull='candidate')
            p=Path(path)/'cfg.json'
            p.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):
                env.reload(p)
        self.assertEqual(env.cfg['hull'],'legacy')
