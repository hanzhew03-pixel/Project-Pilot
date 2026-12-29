import json,unittest
from pathlib import Path
import numpy as np
from soffit import Soffit


class ContactPlaneTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads(Path(__file__).with_name('clip_patch.json').read_bytes())['soffit']
        self.p=Soffit(self.spec,np.array(self.spec['triangles']))
        self.h=np.array([16,16,36])-.03125

    def test_short_and_extended(self):
        for x in (1816,1832,1856):
            c=[x,568,270]
            self.assertIsNone(self.p.contact(c,[0,64,0],self.h)[0])
            t,n=self.p.contact(c,[0,100,0],self.h)
            self.assertAlmostEqual(t,.717427,places=5)
            self.assertAlmostEqual(np.linalg.norm(n),1)
            self.assertLess(n[1],0)

    def test_scope_and_initial_overlap(self):
        for c,d in [([1800,568,270],[0,100,0]),([1832,568,270],[0,100,11]),
                    ([1832,568,180],[0,100,0]),([1832,568,270],[19,100,0])]:
            self.assertIsNone(self.p.contact(c,d,self.h))
        self.assertEqual(self.p.contact([1832,644,270],[0,0,0],self.h)[0],0)
        self.assertIsNone(self.p.contact([1832,568,270],[0,100,0],[0,0,0]))

    def test_malformed_or_wrong_map(self):
        for bad in [dict(x=[5,4]),dict(margin=-.1),dict(faces=[]),dict(triangles=[-200])]:
            with self.assertRaises(ValueError):
                Soffit({**self.spec,**bad},np.array(self.spec['triangles']))
