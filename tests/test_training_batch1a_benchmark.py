"""Tests for Batch 1A 60 Hz physics instrumentation and >=100-route benchmark manifest."""
import copy
import hashlib
import json
from pathlib import Path
import unittest

from training.baselines import scripted_pilot_policy
from training.basic_pilot_v1 import CANONICAL_BASIC_COURSES, rollout_episode
from training.batch0_audit import MANIFEST_PATH as BATCH0_MANIFEST_PATH
from training.batch1a_benchmark import (
    BATCH1A_MANIFEST_PATH,
    PHYSICS_SHA256,
    build_course_from_spec,
    evaluate_batch1a_benchmark,
    load_batch1a_manifest,
    validate_batch1a_manifest,
)
from training.env import MOTION_CONFIG
from training.routes import make_course


BATCH0_MANIFEST_SHA256 = "eec251d8e695c090f587285a4a951fee54588e51d416f365a5c47b7ef0487967"


class TestBatch1APhysicsInstrumentation(unittest.TestCase):
    def test_instrumentation_toggle_is_100pct_identical_on_canonical_courses(self):
        for cname, sd in CANONICAL_BASIC_COURSES:
            bundle = make_course(cname, seed=sd)
            ep_off, _, _, _ = rollout_episode(
                bundle,
                lambda o: scripted_pilot_policy(o, use_stim=False),
                seed=sd,
                enable_physics_instrumentation=False,
            )
            ep_on, _, _, _ = rollout_episode(
                bundle,
                lambda o: scripted_pilot_policy(o, use_stim=False),
                seed=sd,
                enable_physics_instrumentation=True,
            )
            self.assertNotIn("physics_60hz", ep_off)
            self.assertIn("physics_60hz", ep_on)
            ep_on_legacy = {k: v for k, v in ep_on.items() if k != "physics_60hz"}
            self.assertEqual(ep_off, ep_on_legacy, f"legacy ep mismatch on {cname}")

            p60 = ep_on["physics_60hz"]
            self.assertEqual(p60["ticks_total"], ep_on["decisions"] * 3)
            self.assertGreaterEqual(p60["wall_total_abs_disp_hu"], p60["wall_total_net_disp_hu"])
            if cname in ("wall_corridor", "double_wall"):
                self.assertGreater(p60["wall_ticks_total"], 0)
                self.assertGreater(len(p60["wall_segments_progress_net_hu"]), 0)
                self.assertGreater(p60["wall_max_net_disp_hu"], 40.0)


class TestBatch1ABenchmarkManifest(unittest.TestCase):
    def test_frozen_physics_and_batch0_blind_manifest_untouched(self):
        phys_hash = hashlib.sha256(Path(MOTION_CONFIG).read_bytes()).hexdigest()
        self.assertEqual(phys_hash, PHYSICS_SHA256)
        b0_hash = hashlib.sha256(Path(BATCH0_MANIFEST_PATH).read_bytes()).hexdigest()
        self.assertEqual(b0_hash, BATCH0_MANIFEST_SHA256)

    def test_manifest_valid_and_has_at_least_100_isolated_plus_unstuck(self):
        manifest = load_batch1a_manifest(BATCH1A_MANIFEST_PATH)
        self.assertGreaterEqual(manifest["isolated_count"], 100)
        self.assertEqual(manifest["isolated_count"], len(manifest["isolated_routes"]))
        self.assertEqual(manifest["unstuck_count"], 24)
        self.assertEqual(manifest["unstuck_count"], len(manifest["unstuck_scenarios"]))
        partitions = {e["partition"] for e in manifest["isolated_routes"]}
        self.assertEqual(partitions, {"known_distribution", "unseen_layout"})
        mirrors = {e["mirror"] for e in manifest["isolated_routes"]}
        self.assertEqual(mirrors, {False, True})

    def test_manifest_tamper_rejection(self):
        manifest = load_batch1a_manifest(BATCH1A_MANIFEST_PATH)

        bad_phys = copy.deepcopy(manifest)
        bad_phys["physics_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            validate_batch1a_manifest(bad_phys)

        bad_spec = copy.deepcopy(manifest)
        bad_spec["isolated_routes"][0]["spec"]["spawn_yaw"] += 1.0
        with self.assertRaises(ValueError):
            validate_batch1a_manifest(bad_spec)

        bad_dup = copy.deepcopy(manifest)
        bad_dup["isolated_routes"][1] = copy.deepcopy(bad_dup["isolated_routes"][0])
        with self.assertRaises(ValueError):
            validate_batch1a_manifest(bad_dup)

        bad_suite = copy.deepcopy(manifest)
        bad_suite["suite_sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            validate_batch1a_manifest(bad_suite)

    def test_evaluate_unstuck_partition_with_scripted_baseline(self):
        manifest = load_batch1a_manifest(BATCH1A_MANIFEST_PATH)
        res = evaluate_batch1a_benchmark(
            lambda o: scripted_pilot_policy(o, use_stim=False),
            manifest=manifest,
            partitions=("unstuck_eval",),
        )
        self.assertEqual(res["total_evaluated"], 24)
        self.assertEqual(res["dedup_unique_courses"], 24)
        self.assertEqual(res["by_partition"]["unstuck_eval"]["completion_rate"], 1.0)
        self.assertEqual(res["by_partition"]["unstuck_eval"]["fall_rate"], 0.0)
        self.assertEqual(res["by_partition"]["unstuck_eval"]["stuck_rate"], 0.0)
        self.assertGreaterEqual(res["by_partition"]["unstuck_eval"]["worst_5pct_count"], 1)


if __name__ == "__main__":
    unittest.main()
