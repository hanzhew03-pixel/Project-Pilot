import json
import unittest
from dataclasses import replace
from tools.air_delivery import inspect,check_impulse,cases,read
from tools.momentum_lab import fixture
from tools.pilot_sim import Action
from tools.support_window import scene
from tools.urban_arena import PUBLIC


class JumpAudit(unittest.TestCase):
    def test_walkoff(self):
        row,=inspect(42,"rear")
        self.assertEqual(row["reason"],"edge")
        self.assertEqual((row["issued"],row["departure"],row["applied"],row["step"]),
                         (1194,1204,1206,1207))
        self.assertAlmostEqual(row["post_vz"],340-800/60)

    def test_no_claim(self):
        self.assertEqual(inspect(42,"combined"),[])
        with self.assertRaises(ValueError):
            inspect(42,"rear",{})

    def test_duplicates(self):
        source=json.dumps(dict(index=42,case=cases()[42],rear=dict(air=0)))
        with self.assertRaises(ValueError):
            list(read([source,source],"rear"))

    def test_velocity_and_edge(self):
        env=fixture(scene(),(-1050,-1260,30),(0,0,-20),PUBLIC)
        before=env.state
        action=Action(jump=True)
        after=env.step(action)
        check_impulse(before,after,action,PUBLIC.gravity)
        for invalid in (replace(before,jump_held=True),replace(before,grounded=True),
                        replace(before,air_jump=False),replace(before,grace=1)):
            with self.assertRaises(ValueError):
                check_impulse(invalid,after,action,PUBLIC.gravity)
        for invalid in (replace(after,vel=(0,0,0)),replace(after,events=()),
                        replace(after,tick=5),replace(after,pos=before.pos)):
            with self.assertRaises(ValueError):
                check_impulse(before,invalid,action,PUBLIC.gravity)
