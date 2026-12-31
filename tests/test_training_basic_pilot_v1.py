"""Unit tests for Milestone 1 standalone basic movement trainer & closed-loop verifier."""
from pathlib import Path
import tempfile
import unittest
import numpy as np

from training.baselines import scripted_pilot_policy
from training.basic_pilot_v1 import (
    BasicTrainBudget,
    DIVERSE_FAMILIES,
    TRAIN_SEEDS,
    VAL_SEEDS,
    evaluate_basic_checkpoint,
    make_basic_variant,
    rollout_episode,
    train_basic_pilot_v1,
)
from training.routes import make_course


class TestBasicPilotV1(unittest.TestCase):
    def test_diverse_variants_have_distinct_spawns_yaws_and_disjoint_splits(self):
        self.assertFalse(set(TRAIN_SEEDS).intersection(VAL_SEEDS))
        for fam in DIVERSE_FAMILIES:
            b0 = make_basic_variant(fam, seed=100)
            b1 = make_basic_variant(fam, seed=101)
            self.assertNotEqual(b0.route.name, b1.route.name)
            diff_spawn = b0.route.spawn != b1.route.spawn
            diff_yaw = b0.route.spawn_yaw != b1.route.spawn_yaw
            diff_wps = tuple(w.pos for w in b0.route.waypoints) != tuple(w.pos for w in b1.route.waypoints)
            self.assertTrue(diff_spawn or diff_yaw or diff_wps, f"{fam} produced duplicate route for distinct seeds")

    def test_continuous_wall_run_metrics_track_sustained_contact_and_displacement(self):
        bundle = make_course("wall_corridor", seed=0)
        ep, infer_ms, _, _ = rollout_episode(
            bundle, lambda o: scripted_pilot_policy(o, use_stim=False), seed=0
        )
        self.assertTrue(ep["completed"])
        self.assertFalse(ep["fell"])
        self.assertGreaterEqual(ep["wall_segments_sustained"], 1)
        self.assertGreater(ep["wall_max_duration_s"], 0.4)
        self.assertGreater(ep["wall_max_disp_hu"], 150.0)
        self.assertGreater(len(infer_ms), 10)

    def test_tiny_bounded_train_and_standalone_checkpoint_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "smoke_basic.npz"
            budget = BasicTrainBudget(
                hidden_sizes=(32, 32),
                seed=7,
                initial_epochs=2,
                dagger_rounds=0,
                batch_size=64,
                max_samples=512,
                max_wall_seconds=60.0,
            )
            res = train_basic_pilot_v1(ckpt, budget=budget)
            self.assertTrue(ckpt.exists())
            self.assertEqual(len(res["checkpoint_sha256"]), 64)
            self.assertGreater(res["parameter_count"], 1000)

            ev = evaluate_basic_checkpoint(ckpt)
            self.assertEqual(ev["model_summary"]["obs_dim"], 47)
            self.assertEqual(ev["model_summary"]["action_nvec"], [3, 3, 5, 2, 2, 2, 4])
            self.assertFalse(ev["model_summary"]["allow_tactical"])
            self.assertFalse(ev["canonical_4_courses"]["policy"]["is_scripted_baseline"])
            self.assertTrue(ev["canonical_4_courses"]["scripted_baseline"]["is_scripted_baseline"])
            self.assertEqual(ev["unseen_blind_layouts"]["policy"]["overall"]["episodes_total"], 3)


if __name__ == "__main__":
    unittest.main()
