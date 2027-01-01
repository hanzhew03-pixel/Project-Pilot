import json
import tempfile
import unittest
from pathlib import Path

from motion import Arena, load
from test_substep11 import _tall_wall_world, CANDIDATE


class SynchronousKick(unittest.TestCase):
    def simulate(self, enabled=True, held=False, duck=True, offset=None, yaw=90, stim=False):
        e=Arena(_tall_wall_world(),CANDIDATE,mode='off')
        if enabled:
            e.cfg['sync_duck_kick']=True
        e.reset([83.9,0.,120.])
        e.vel[:]=[0.,300.,0.]
        def drive(crouch, jump=False):
            e.step((1,0),sprint=True,crouch=crouch,jump=jump,wall_side=(1,0,0),
                   view_yaw=yaw,view_pitch=0.,jump_offset=offset if jump else None,
                   tactical=stim and not jump)
        drive(False)
        for _ in range(22):
            drive(held)
        drive(duck,True)
        self.assertIn('kick',e.events)
        self.assertNotIn('wall_detach',e.events)
        return e.wall_transition['contact_vel']

    def test_impulse(self):
        for stim in [False,True]:
            a=self.simulate(False,stim=stim)
            b=self.simulate(stim=stim)
            self.assertAlmostEqual(a[0],-205)
            self.assertAlmostEqual(b[0],-275)
            self.assertEqual(tuple(a[1:]),tuple(b[1:]))

    def test_exclusions(self):
        for case in [dict(held=True),dict(duck=False),dict(offset=.003),dict(yaw=65)]:
            self.assertEqual(tuple(self.simulate(False,**case)),tuple(self.simulate(**case)))

    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'cfg.json'
            frozen=CANDIDATE.with_name('config_motion_90_v1_frozen.json')
            e=Arena(_tall_wall_world(),frozen,mode='off')
            c=load(frozen)
            c['sync_duck_kick']=True
            p.write_text(json.dumps(c))
            e.reload(p)
            self.assertTrue(e.cfg['sync_duck_kick'])
            c['sync_duck_kick']=1
            p.write_text(json.dumps(c))
            with self.assertRaises(ValueError):
                e.reload(p)
            self.assertIs(e.cfg['sync_duck_kick'],True)
            e.reload(frozen)
            self.assertFalse(e.cfg.get('sync_duck_kick',False))
