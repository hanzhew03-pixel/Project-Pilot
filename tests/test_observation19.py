"""Synthetic sampling edges. No map, game or formal holdout needed."""
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
import numpy as np
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/headless_arena'))
import live_gate_runner11 as l

arena = SimpleNamespace(cfg={'hz': 60})


def frame(i, z, vz, floor=False):
    return l.M90Frame(i+1, i/10, (0., 0., z), (0., 0., vz), 0., 0., 0., 0.,
                      floor, False, False, 0, False, False, False)


def replay(skill, frames, events=(), landing=13):
    def rollout(*args, schedule, **kwargs):
        return [l.gx.TraceSample(t=i/60, pos=(0., 0., max(0., landing-i)),
                                 vel=(0., 0., -100.-10*i if i < landing else 0.),
                                 grounded=i >= landing)
                for i in range(len(schedule)+1)]
    with patch.object(l, '_run_60hz_causal_arena', side_effect=rollout):
        return l.slice_and_replay_maneuver(arena, skill, frames, events)


class TestObservation(unittest.TestCase):
    def test_slope_touch_survives_positive_exit_velocity(self):
        class Slope:
            layers = ('off',)
            hit = False

            def trace(self, pos, delta, half, mode):
                if not self.hit and delta[1] < -1 and delta[2] < -1:
                    self.hit = True
                    return .5, np.array([0., 1., 4.])/np.sqrt(17)

        a = l.Arena(Slope(), l.DEFAULT_CANDIDATE_CONFIG, mode='off')
        a.reset((0., 0., 150.))
        a.vel[:] = (0., -400., -300.)
        a.step()
        self.assertGreater(a.vel[2], 0.)
        self.assertAlmostEqual(a.floor_touch['time'], .5/a.cfg['hz'])
        self.assertLess(a.floor_touch['approach'][2], 0.)
        a.step()
        self.assertIsNone(a.floor_touch)

    def test_kick_first_contact_and_window(self):
        def sample(t, ground=False):
            return l.gx.TraceSample(t=t, pos=(0., 0., 0.), vel=(0., 0., 0.), grounded=ground)
        trace = [sample(i/60., i==18) for i in range(19)]
        first = sample(.19, True)
        earlier = sample(.01, True)
        a = l._kick_to_contact(trace, 4, [earlier,first], [0.,.1,.2,.3])
        self.assertIs(a[-1], first)
        self.assertEqual([s.t for s in a], [0.,.1,.19])
        with self.assertRaisesRegex(ValueError, 'observation window'):
            l._kick_to_contact(trace, 4, [earlier], [0.,.1,.2])
        self.assertIs(l._kick_to_contact(trace, 4, [], [0.,.1,.2,.3])[-1], trace[-1])

    fall = [frame(0, 32, -100), frame(1, 19, -160), frame(2, 0, 0, True)]
    jump = [frame(0, 0, 0, True), frame(1, 25, 240), frame(2, 46, 180),
            frame(3, 61, 120), frame(4, 84, 270), frame(5, 108, 210),
            frame(6, 0, 0, True)]

    def double(self, when, frames=None):
        evt = l.M90Event('double_jump', when, (0., 0., 61.), (0., 0., 120.))
        return replay('double_jump', frames or self.jump, [evt])[0]

    def test_observed_extra_frame(self):
        a, b = replay('freefall', self.fall + [frame(3, 0, 0, True)])
        self.assertEqual([s.t for s in a], [s.t for s in b])
        self.assertEqual([l.gx.extract_freefall(x).record['duration'] for x in (a,b)], [.2,.3])

    def test_no_future_landing(self):
        a, b = replay('freefall', self.fall)
        with self.assertRaisesRegex(ValueError, 'landing contact'):
            l.gx.extract_freefall(b)
        self.assertEqual(a[-1].t, b[-1].t)

    def test_exact_landing(self):
        a, b = replay('freefall', self.fall, landing=12)
        self.assertTrue(a[-1].grounded and b[-1].grounded)

    def test_callback_before_or_at_impulse(self):
        for t in (.299, .3, .4):
            a = self.double(t)
            self.assertEqual([s.t for s in a if 'double' in s.events], [.4])
            self.assertAlmostEqual(l.gx.extract_double_jump(a).record['second_impulse'], 210.)

    def test_no_impulse(self):
        with self.assertRaisesRegex(ValueError, 'no observed'):
            self.double(.3, self.jump[:4] + [frame(4,70,60),frame(5,73,0),self.jump[-1]])

    def test_wrong_interval(self):
        with self.assertRaisesRegex(ValueError, 'mistimed'):
            self.double(.15)


if __name__ == '__main__':
    unittest.main()
