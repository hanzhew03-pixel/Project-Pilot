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

    def test_traces0e5_wall_and_turn_replay_expose_post_idle_and_spatial_zy(self):
        # Synthetic 0e5d8e8-schema wall trial verifying entry, release_vz_post_idle, and spatial z(y).
        wall_trial = {
            "trial_id": 1,
            "action": "wall",
            "origin_seq": 1,
            "t_host_release_s": 0.80,
            "wall_normal_inferred": [-1, 0, 0],
            "pre_contact_sample": {
                "seq": 1,
                "t_engine_s": 0.20,
                "pos_hu": [0.0, 0.0, 0.0],
                "vel_hu_s": [217.5, 142.5, 272.9],
                "yaw_engine_deg": 64.0,
            },
            "samples": [
                {"seq": 0, "t_engine_s": 0.0, "pos_hu": [-50.0, 0.0, 0.0], "vel_hu_s": [0.0, 0.0, 0.0],
                 "event_kind": "sample", "is_wall_running": False, "yaw_engine_deg": 0.0},
                {"seq": 1, "t_engine_s": 0.20, "pos_hu": [0.0, 0.0, 0.0], "vel_hu_s": [217.5, 142.5, 272.9],
                 "event_kind": "leave", "is_wall_running": False, "yaw_engine_deg": 64.0},
                {"seq": 2, "t_engine_s": 0.50, "pos_hu": [17.16, 80.0, 44.0], "vel_hu_s": [0.0, 290.0, 15.0],
                 "event_kind": "sample", "is_wall_running": True, "yaw_engine_deg": 85.0},
            ],
            "engine_edges": [
                {"event_kind": "wall_start", "t_engine_s": 0.278, "pos_hu": [16.9, 11.0, 19.7], "vel_hu_s": [217.5, 142.5, 225.4]},
                {"event_kind": "key_release", "t_engine_s": 0.80, "pos_hu": [17.16, 175.0, 38.0], "vel_hu_s": [0.0, 355.0, -42.0]},
            ],
        }
        ev = ab.evaluate_traces0e5_bundle([wall_trial], cfg_a=CONFIG, cfg_b=CANDIDATE)
        self.assertEqual(ev["config_b"]["wall"]["trials"], 1)
        self.assertEqual(ev["config_b"]["wall"]["spatial_zy_samples"], 1)
        self.assertIsNotNone(ev["config_b"]["wall"]["mae"]["spatial_zy"])
        self.assertLess(ev["config_b"]["wall"]["mae"]["entry_z"], ev["config_a"]["wall"]["mae"]["entry_z"])
        # Verify post-idle vertical velocity shifts downward relative to contact_vel on candidate release.
        sim_b = ab.replay_traces0e5_wall(wall_trial, CANDIDATE)
        self.assertLess(sim_b["release_vz_post_idle"], sim_b["release_vz_contact"])

    def test_prerotated_lurch_and_key_yaw_order_diagnostic(self):
        # Synthetic pre-rotated W -> A transition (25 deg before switch, mouse continues
        # inside the same 60 Hz step from 25 -> 30 deg after key press).
        trial = {
            "batch": 5,
            "keys": [
                [0.0, "W", 1],
                [0.20, "jump", 1],
                [0.27, "jump", 0],
                [0.39, "W", 0],
                [0.39, "A", 1],
                [0.95, "A", 0],
            ],
            "mouse": [
                [0.30, -400, 12.0],
                [0.388, -400, 25.0],
                [0.395, -200, 30.0],
                [0.50, -600, 60.0],
                [0.65, -600, 90.0],
            ],
        }
        r_step = ab.replay_host_turn(trial, CANDIDATE, key_yaw_order=False)
        r_key = ab.replay_host_turn(trial, CANDIDATE, key_yaw_order=True)
        # Both must trigger smooth lurch (> 70 deg turn, > 180 HU/s exit speed) and
        # key_yaw_order uses the earlier 25 deg yaw rather than 30 deg at the edge.
        self.assertGreater(r_step["turn_degrees"], 70.0)
        self.assertGreater(r_key["turn_degrees"], 70.0)
        self.assertGreater(r_step["exit_speed"], 180.0)
        self.assertGreater(r_key["exit_speed"], 180.0)
        self.assertNotAlmostEqual(r_step["exit_speed"], r_key["exit_speed"], places=2)


if __name__ == "__main__":
    unittest.main()
