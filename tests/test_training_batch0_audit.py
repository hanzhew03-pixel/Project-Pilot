"""Unit tests for Batch 0 diagnostic replay & wall-contact audit helpers."""
import copy
import hashlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from training.baselines import scripted_pilot_policy
from training.batch0_audit import (
    EAST_LEAGUE_SEED,
    FRESH_BLIND_SEED,
    MANIFEST_PATH,
    MODEL_SPECS,
    PHYSICS_SHA256,
    _same_wall,
    _summarize_loiter_intervals,
    _summarize_low_speed,
    route_spec_dict,
    route_spec_sha256,
    route_spec_sha256_from_dict,
    route_spec_signature_from_dict,
    trace_rollout,
    validate_split_manifest_data,
)
from training.basic_pilot_v1 import rollout_episode
from training.env import MOTION_CONFIG
from training.routes import make_course


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class TestBatch0Audit(unittest.TestCase):
    def test_frozen_physics_and_checkpoint_specs_are_pinned(self):
        self.assertEqual(_sha256(MOTION_CONFIG), PHYSICS_SHA256)
        self.assertEqual(PHYSICS_SHA256, "21e1b975da9a0a20d17305899bf450a18cad486ada5d64331a5d4b87a1f4d49d")
        self.assertEqual(set(MODEL_SPECS), {"pilot_long_champion_v1.npz", "pilot_wall_champion_v1.npz"})
        for spec in MODEL_SPECS.values():
            self.assertEqual(len(spec["sha256"]), 64)
            self.assertEqual(spec["expected_hidden"], (192, 192))
            self.assertEqual(spec["expected_params"], 51286)

    def test_frozen_split_manifest_has_regression_and_disjoint_fresh_blind(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        validate_split_manifest_data(manifest)
        self.assertEqual(manifest["old_east_league"]["seed"], EAST_LEAGUE_SEED)
        self.assertEqual(manifest["fresh_blind"]["seed"], FRESH_BLIND_SEED)
        self.assertNotEqual(manifest["fresh_blind"]["seed"], manifest["old_east_league"]["seed"])
        self.assertEqual(manifest["old_east_league"]["regression_route_numbers_1based"], [3, 9])

        old_routes = manifest["old_east_league"]["routes"]
        self.assertEqual(len(old_routes), 10)
        self.assertEqual(
            [r["name"] for r in old_routes if r["role"] == "regression"],
            ["ac_blind_east_long_02", "ac_blind_east_long_08"],
        )
        self.assertEqual(
            [r["spec_sha256"] for r in old_routes if r["role"] == "regression"],
            [
                "ebf06e27f2e981bb67e47b0aae761b82b14868edb41f8ca6dd0aa969d3e26640",
                "5a492d517731a8a0c1e99d1a4b584bff09dcd74f98b22e56f695685e9454513a",
            ],
        )
        self.assertTrue(all(r["role"] == "retired_old_blind" for i, r in enumerate(old_routes, 1) if i not in (3, 9)))

        fresh_routes = manifest["fresh_blind"]["routes"]
        self.assertEqual(len(fresh_routes), 10)
        self.assertTrue(all(r["role"] == "fresh_unseen_blind" for r in fresh_routes))
        self.assertEqual(
            [r["name"] for r in fresh_routes],
            [f"ac_blind_east_holdout_v2_{i:02d}" for i in range(10)],
        )
        old_hashes = {r["spec_sha256"] for r in old_routes}
        fresh_hashes = {r["spec_sha256"] for r in fresh_routes}
        old_sigs = {route_spec_signature_from_dict(r["spec"]) for r in old_routes}
        fresh_sigs = {route_spec_signature_from_dict(r["spec"]) for r in fresh_routes}
        self.assertEqual(len(old_hashes), 10)
        self.assertEqual(len(fresh_hashes), 10)
        self.assertFalse(old_hashes & fresh_hashes)
        self.assertFalse(old_sigs & fresh_sigs)

    def test_manifest_validation_rejects_tampering(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

        bad_seed = copy.deepcopy(manifest)
        bad_seed["fresh_blind"]["seed"] = bad_seed["old_east_league"]["seed"]
        with self.assertRaises(ValueError):
            validate_split_manifest_data(bad_seed)

        bad_hash = copy.deepcopy(manifest)
        bad_hash["physics_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            validate_split_manifest_data(bad_hash)

        bad_role = copy.deepcopy(manifest)
        bad_role["old_east_league"]["routes"][2]["role"] = "retired_old_blind"
        with self.assertRaises(ValueError):
            validate_split_manifest_data(bad_role)

        bad_spec = copy.deepcopy(manifest)
        bad_spec["fresh_blind"]["routes"][0]["spec"]["spawn"][0] += 1.0
        with self.assertRaises(ValueError):
            validate_split_manifest_data(bad_spec)

        overlap = copy.deepcopy(manifest)
        overlap["fresh_blind"]["routes"][0] = copy.deepcopy(overlap["old_east_league"]["routes"][0])
        overlap["fresh_blind"]["routes"][0]["slot_1based"] = 1
        overlap["fresh_blind"]["routes"][0]["role"] = "fresh_unseen_blind"
        overlap["fresh_blind"]["routes"][0]["name"] = "ac_blind_east_holdout_v2_00"
        overlap["fresh_blind"]["routes"][0]["spec"]["name"] = "ac_blind_east_holdout_v2_00"
        overlap["fresh_blind"]["routes"][0]["spec_sha256"] = route_spec_sha256_from_dict(
            overlap["fresh_blind"]["routes"][0]["spec"]
        )
        with self.assertRaises(ValueError):
            validate_split_manifest_data(overlap)

    def test_same_wall_normal_comparison(self):
        self.assertTrue(_same_wall([0.0, 1.0, 0.0], [0.0, 1.0, 0.0]))
        self.assertFalse(_same_wall([0.0, 1.0, 0.0], [0.0, -1.0, 0.0]))
        self.assertFalse(_same_wall([1.0, 0.0, 0.0], [0.0, 1.0, 0.0]))
        self.assertTrue(_same_wall([0.970198, 0.242313, 0.0], [1.0, 0.0, 0.0], threshold=0.9))
        self.assertFalse(_same_wall(None, [0.0, 1.0, 0.0]))
        self.assertFalse(_same_wall([0.0, 0.0, 0.0], [0.0, 1.0, 0.0]))

    def test_route_spec_dict_hash_and_signature(self):
        wp = lambda name, pos: SimpleNamespace(
            name=name, pos=pos, radius_xy=64.0, radius_z=72.0, require_ground=False
        )
        route = SimpleNamespace(
            name="mock_route",
            spawn=(1.5, -2.5, 12.0),
            spawn_yaw=45.0,
            time_limit=30.0,
            fall_z=-100.0,
            min_wallruns=0,
            waypoints=[wp("wp1", (10.0, 20.0, 12.0)), wp("wp2", (30.0, 40.0, 12.0))],
        )
        spec = route_spec_dict(route)
        expected_hash = route_spec_sha256(route)
        self.assertEqual(expected_hash, route_spec_sha256_from_dict(spec))
        self.assertEqual(route_spec_sha256_from_dict(json.loads(json.dumps(spec))), expected_hash)
        self.assertEqual(
            route_spec_signature_from_dict(spec),
            ((1.5, -2.5, 12.0), 45.0, ((10.0, 20.0, 12.0), (30.0, 40.0, 12.0))),
        )

    def test_loiter_and_low_speed_interval_summaries(self):
        def row(d, loiter, speed):
            return {
                "d": d, "t": round(d * 0.05, 2),
                "info": {"loiter_s": loiter, "speed_xy": speed},
                "pre": {"feet": [float(d), 0.0, 0.0]},
                "post": {"feet": [float(d) + 0.1, 0.0, 0.0]},
            }

        rows = [
            row(0, 0.0, 100.0),
            row(1, 0.05, 20.0),
            row(2, 0.10, 10.0),
            row(3, 0.15, 15.0),
            row(4, 0.0, 80.0),
            row(5, 0.05, 30.0),
            row(6, 0.0, 25.0),
            row(7, 0.0, 5.0),
            row(8, 0.0, 90.0),
        ]
        loiter = _summarize_loiter_intervals(rows)
        self.assertEqual(len(loiter), 2)
        self.assertEqual((loiter[0]["start_decision"], loiter[0]["end_decision"]), (1, 3))
        self.assertAlmostEqual(loiter[0]["max_loiter_s"], 0.15)
        self.assertEqual((loiter[1]["start_decision"], loiter[1]["end_decision"]), (5, 5))
        self.assertAlmostEqual(loiter[1]["max_loiter_s"], 0.05)

        low = _summarize_low_speed(rows, threshold=50.0)
        self.assertEqual(len(low), 2)
        self.assertEqual((low[0]["start_decision"], low[0]["end_decision"]), (1, 3))
        self.assertEqual((low[1]["start_decision"], low[1]["end_decision"]), (5, 7))
        self.assertLess(low[0]["min_speed_hu_s"], 11.0)
        self.assertLess(low[1]["min_speed_hu_s"], 6.0)

    def test_trace_rollout_matches_rollout_episode_legacy_wall_metrics(self):
        bundle = make_course("wall_corridor", seed=0)
        policy = lambda o: scripted_pilot_policy(o, use_stim=False)
        official, _, _, _ = rollout_episode(bundle, policy, seed=0)
        traced = trace_rollout(
            bundle, policy, seed=0, decision_ticks=3, max_decisions=600,
            include_decisions=True,
        )
        for key in ("completed", "reason", "waypoints", "elapsed_s"):
            self.assertEqual(traced[key], official[key], key)
        legacy = traced["legacy_rollout_episode"]
        for key in (
            "wall_segments_sustained", "wall_segments_hu",
            "wall_max_duration_s", "wall_total_duration_s",
            "wall_max_disp_hu", "wall_total_disp_hu",
        ):
            self.assertEqual(legacy[key], official[key], key)
        wd = traced["wall_decision"]
        self.assertEqual(wd["wall_segments_sustained"], official["wall_segments_sustained"])
        self.assertEqual(wd["wall_segments_hu"], official["wall_segments_hu"])
        self.assertEqual(wd["wall_max_duration_s"], official["wall_max_duration_s"])
        self.assertEqual(wd["wall_total_duration_s"], official["wall_total_duration_s"])
        self.assertEqual(wd["wall_max_disp_hu"], official["wall_max_disp_hu"])
        self.assertEqual(wd["wall_total_disp_hu"], official["wall_total_disp_hu"])
        w6 = traced["wall_60hz"]
        self.assertGreater(w6["on_wall_ticks"], 0)
        self.assertEqual(traced["decisions"], official["decisions"])
        self.assertEqual(w6["tick_count"], traced["decision_count"] * 3)
        self.assertEqual(
            w6["on_wall_ticks"],
            sum(
                1 for row in traced["decisions_log"] for tick in row["ticks"]
                if tick["after_wall"] is not None
            ),
        )


if __name__ == "__main__":
    unittest.main()
