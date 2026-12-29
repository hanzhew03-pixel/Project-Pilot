"""Unit tests for open-loop A/B replay harness (ab_replay11.py)."""
import unittest
from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import ab_replay11 as ab  # noqa: E402
from motion import CONFIG  # noqa: E402

CANDIDATE = CONFIG.with_name("config_candidate_substep11.json")


class ABReplayHarnessTests(unittest.TestCase):
    def test_host_turn_replay_separates_baseline_and_candidate_standing_lurch(self):
        # Synthetic standing W->A switch at +95 ms post-jump with no mouse rotation.
        trial = {
            "batch": 2,
            "keys": [
                [0.0, "W", 1],
                [0.20, "jump", 1],
                [0.27, "jump", 0],
                [0.295, "W", 0],
                [0.295, "A", 1],
                [0.90, "A", 0],
            ],
            "mouse": [],
            "baseline": {
                "turn_degrees": [44.3, 13.0],
                "lateral_distance": [140.0, 50.0],
                "exit_speed": [221.7, 266.8],
            },
        }
        ev = ab.evaluate_host_bundle([trial], cfg_a=CONFIG, cfg_b=CANDIDATE, batches={2})
        self.assertEqual(ev["config_a"]["passed_90"], 0)
        self.assertEqual(ev["config_b"]["passed_90"], 1)
        self.assertLess(ev["config_b"]["mae"]["turn_degrees"], 1.0)
        self.assertLess(ev["config_b"]["mae"]["exit_speed"], 1.0)

    def test_host_turn_replay_strictly_ignores_measured_samples(self):
        # Corrupting or omitting 'samples' must have ZERO effect on open-loop replay output.
        base_trial = {
            "batch": 1,
            "keys": [[0.0, "W", 1], [0.20, "jump", 1], [0.27, "jump", 0], [1.10, "W", 0]],
            "mouse": [[0.25 + 0.015 * i, -100, 3.0 * (i + 1)] for i in range(40)],
        }
        noisy_trial = dict(base_trial, samples=[[0, "sample", 0.0, None, 999.0, 0, 0, 0, 1, 0, 9999, 9999, 9999, 9999, 9999, 9999]])
        r1 = ab.replay_host_turn(base_trial, CANDIDATE)
        r2 = ab.replay_host_turn(noisy_trial, CANDIDATE)
        self.assertEqual(r1, r2)

    def test_wall12_open_wall_replay_respects_wall_limit_override(self):
        # Synthetic open-wall trial mirroring wall12 batch 3 geometry (+X travel, +Y wall at 17.16).
        trial = {
            "batch": 3,
            "trial": 0,
            "samples": [
                [0, 0.0, 1.0, 0.0, 0.0, 0.0, 142.5, 217.5, 100.0, "sample", 26.0, False, False],
                [3, 0.1, 1.0, 15.0, 17.1587, 10.0, 160.0, 0.0, 80.0, "sample", 0.0, True, True],
            ],
            "events": [
                [2, 0.08, 1.0, 11.4, 17.1587, 6.0, 142.5, 217.5, 100.0, "wall_start"],
                [20, 1.83, 1.0, 610.0, 17.1587, -56.0, 375.0, 0.0, -58.0, "wall_detach"],
            ],
        }
        r150 = ab.replay_wall12_open_wall(trial, CANDIDATE, wall_limit_override=1.5)
        r175 = ab.replay_wall12_open_wall(trial, CANDIDATE, wall_limit_override=1.75)
        self.assertAlmostEqual(r150["duration"], 1.5, places=3)
        self.assertAlmostEqual(r175["duration"], 1.75, places=3)
        self.assertGreater(r175["distance"], r150["distance"] + 80.0)


if __name__ == "__main__":
    unittest.main()
