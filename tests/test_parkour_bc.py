import importlib.util
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("numpy"), "optional NumPy")
class ImitationTests(unittest.TestCase):
    def test_split_and_student(self):
        from tools import parkour_bc as bc
        self.assertEqual(len(set(bc.TRAIN + bc.DEV + bc.TEST)), 21)
        p = []
        for a, b in zip(bc.SHAPE, bc.SHAPE[1:]):
            p.extend([bc.np.zeros((a, b)), bc.np.zeros(b)])
        obs = bc.Parkour().reset()
        with patch.object(bc, "guide", side_effect=AssertionError):
            self.assertEqual(bc.policy(p)(obs), bc.Keys())
            p[-1][0] = 1.
            self.assertTrue(bc.policy(p)(obs).w)
