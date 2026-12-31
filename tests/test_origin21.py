"""Validate pre-collection checks without modifying game files or manifests."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import copy
import tempfile
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/headless_arena'))
import live_gate_runner11 as l


class TestOrigins(unittest.TestCase):
    def setUp(self):
        self.arena = SimpleNamespace(half=lambda crouch: (1,1,1 if crouch else 2),
                                     overlap=lambda p,h: p[2]+h[2]>5)
        self.jobs=[dict(session='s1', order=['freefall'],
                        trials={'freefall':dict(origin=[0,0,3])})]

    def test_standing_and_immutable(self):
        l.preflight_motion_origins(self.arena,self.jobs)
        self.jobs[0]['trials']['freefall']['origin'][2]=3.5
        snapshot=copy.deepcopy(self.jobs)
        with self.assertRaisesRegex(ValueError,'s1.*freefall'):
            l.preflight_motion_origins(self.arena,self.jobs)
        self.assertEqual(self.jobs,snapshot)

    def test_bad_inputs(self):
        for value in ([0,1],[0,0,float('nan')],[0,float('inf'),0]):
            self.jobs[0]['trials']['freefall']['origin']=value
            with self.assertRaises(ValueError):
                l.preflight_motion_origins(self.arena,self.jobs)
        with self.assertRaises(ValueError):
            l.preflight_motion_origins(self.arena,[])

    def test_no_output_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'m.json'
            b=Path(d)/'s.json'
            a.write_text('existing')
            with patch.object(l,'Geometry',return_value=None), patch.object(l,'Arena',return_value=self.arena):
                with self.assertRaisesRegex(ValueError,'standing hull'):
                    l.main(['write-manifests','--revision','test','--out-motion',str(a),'--out-stim',str(b)])
            self.assertEqual(a.read_text(),'existing')
            self.assertFalse(b.exists())


if __name__=='__main__':
    unittest.main()
