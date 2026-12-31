import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration22'))
from test_compare22 import trajectory
from precheck22 import l
import observation22 as obs


class Review(unittest.TestCase):
    def test_nonfinite_direct(self):
        a=trajectory(7.)
        a[0]=SimpleNamespace(**vars(a[0]))
        a[0].pos=(float('nan'),0.,20.)
        with patch.object(obs.gx,'extract_freefall',side_effect=AssertionError):
            self.assertIsNone(obs.vertical_crossing(a))

    def test_derived_value_error(self):
        a,b=trajectory(7.),trajectory(8.)
        fn=obs.gx.EXTRACTORS['freefall']
        with patch.object(obs.gx,'extract_freefall',side_effect=[fn(a),ValueError('short')]):
            self.assertEqual(obs.paired('freefall',a,b),(fn(a),fn(b),'original_pair'))

    def test_raw_error_first(self):
        with patch.object(obs,'vertical_crossing',side_effect=AssertionError):
            with self.assertRaises(ValueError):
                obs.paired('freefall',trajectory(7.),trajectory(8.)[:-1])

    def test_unexpected_failure(self):
        with patch.object(obs.gx,'extract_freefall',side_effect=RuntimeError('unexpected')):
            with self.assertRaises(RuntimeError):
                obs.paired('freefall',trajectory(7.),trajectory(8.))

    def test_unknown_protocol(self):
        with self.assertRaisesRegex(ValueError,'unknown observation'):
            l.gx.build_session_row('s','src','v',{}, {},observation='typo')


if __name__=='__main__':
    unittest.main()
