"""Reject incomplete passes even when the simulator reports finish."""
import unittest
from importlib.util import find_spec

if find_spec("numpy"):
    from tools.bc_paired import clean


@unittest.skipUnless(find_spec("numpy"), "requires NumPy")
class CrossCriteria(unittest.TestCase):
    def test_roof(self):
        self.assertTrue(clean("bc1", dict(end="finish", gates=5)))
        self.assertFalse(clean("bc1", dict(end="finish", gates=4)))
        self.assertFalse(clean("bc1", dict(end="timeout", gates=5)))

    def test_course(self):
        row = dict(end="finish", gates=12, errors=0)
        self.assertTrue(clean("bc2", row))
        for change in (dict(gates=11), dict(errors=1), dict(errors=None), dict(end="fall")):
            self.assertFalse(clean("bc2", row | change))

    def test_canyon(self):
        row = dict(end="finish", chain=(2, 3, 4), errors=0)
        self.assertTrue(clean("bc3", row))
        for change in (dict(chain=(2, 4, 3)), dict(errors=1), dict(end="timeout")):
            self.assertFalse(clean("bc3", row | change))
