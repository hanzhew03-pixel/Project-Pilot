"""Unit tests for D-057 points-based multi-model league scorer (docs/POINTS_LEAGUE_SPEC.md)."""
import unittest

from training.baselines import scripted_pilot_policy
from training.basic_pilot_v1 import rollout_episode
from training.points_league import score_league_round_points
from training.routes import make_course


def _ep(
    course="r0",
    *,
    completed=True,
    fell=False,
    elapsed_s=10.0,
    time_limit=30.0,
    mean_speed_xy=250.0,
    peak_speed_xy=300.0,
    wall_segments=(),
    effective_wall_kick_count=0,
    wall_to_wall_transfer_count=0,
    effective_hop_count=0,
    effective_hop_chains=(),
    longest_high_speed_300_raw_s=0.0,
    fast_drop_recovery_count=0,
    post_drop_slow_events=0,
    idle_or_slow_walk_s=0.0,
):
    return {
        "course": course,
        "completed": completed,
        "fell": fell,
        "elapsed_s": elapsed_s,
        "time_limit": time_limit,
        "mean_speed_xy": mean_speed_xy,
        "physics_60hz": {
            "wall_segments_net_hu": list(wall_segments),
            "effective_wall_kick_count": effective_wall_kick_count,
            "wall_to_wall_transfer_count": wall_to_wall_transfer_count,
            "effective_hop_count": effective_hop_count,
            "effective_hop_chains": list(effective_hop_chains),
            "longest_high_speed_300_raw_s": longest_high_speed_300_raw_s,
            "peak_speed_xy_60hz": peak_speed_xy,
            "fast_drop_recovery_count": fast_drop_recovery_count,
            "post_drop_slow_events": post_drop_slow_events,
            "idle_or_slow_walk_s": idle_or_slow_walk_s,
        },
    }


class TestPointsLeagueScorer(unittest.TestCase):
    def test_placement_first_fall_grace_and_anti_farming(self):
        # M4's 1st fall in the round -> 0 extra fall penalty (only -15 incomplete), 0 action pts
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=8.0, mean_speed_xy=300.0, peak_speed_xy=340.0)],
            "M2": [_ep("r0", elapsed_s=9.0, mean_speed_xy=280.0, peak_speed_xy=330.0)],
            "M3": [_ep("r0", completed=False, fell=False, elapsed_s=30.0, mean_speed_xy=100.0,
                       peak_speed_xy=500.0, wall_segments=[300.0],
                       effective_wall_kick_count=3, wall_to_wall_transfer_count=2,
                       effective_hop_count=6, effective_hop_chains=[4],
                       longest_high_speed_300_raw_s=5.0, fast_drop_recovery_count=2)],
            "M4": [_ep("r0", completed=False, fell=True, elapsed_s=5.0, mean_speed_xy=200.0,
                       peak_speed_xy=600.0, wall_segments=[300.0],
                       effective_hop_count=6, effective_hop_chains=[4],
                       longest_high_speed_300_raw_s=5.0, fast_drop_recovery_count=2)],
        })
        bm = res["by_model"]
        self.assertEqual(bm["M1"]["rank_points"], 25.0)
        self.assertEqual(bm["M2"]["rank_points"], 16.0)
        self.assertEqual(bm["M3"]["rank_points"], -15.0)
        self.assertEqual(bm["M4"]["rank_points"], -15.0)
        self.assertEqual(bm["M4"]["fall_extra_penalty"], 0.0)
        for m in ("M3", "M4"):
            self.assertEqual(bm[m]["wall_points"], 0.0)
            self.assertEqual(bm[m]["wall_kick_points"], 0.0)
            self.assertEqual(bm[m]["hop_points"], 0.0)
            self.assertEqual(bm[m]["high_speed_points"], 0.0)
            self.assertEqual(bm[m]["peak_speed_points"], 0.0)
            self.assertEqual(bm[m]["drop_recovery_points"], 0.0)
        self.assertEqual(bm["M1"]["peak_speed_points"], 8.0)
        self.assertEqual(bm["M2"]["peak_speed_points"], 4.0)

    def test_progressive_fall_penalty_escalates_from_second_fall(self):
        # 5 falls across 5 routes -> extra fall penalties: 0, -8, -16, -24, -32
        ok_eps = [_ep(f"r{i}", elapsed_s=10.0, mean_speed_xy=260.0) for i in range(5)]
        fall_eps = [_ep(f"r{i}", completed=False, fell=True, elapsed_s=5.0, mean_speed_xy=260.0) for i in range(5)]
        res = score_league_round_points({"M_ok": ok_eps, "M_fall": fall_eps})
        expected = [0.0, -8.0, -16.0, -24.0, -32.0]
        for i in range(5):
            self.assertEqual(res["per_route"][i]["by_model"]["M_fall"]["fall_extra_penalty"], expected[i])
        self.assertEqual(res["by_model"]["M_fall"]["fall_extra_penalty"], -80.0)

    def test_detour_friendly_wall_bonus_and_wall_kick_transfer(self):
        # Detour wall-run (even if net_progress_hu <= 0 on a flank) counts on completed run!
        # <3 ticks or <40 HU still rejected.
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, wall_segments=[300.0],
                       effective_wall_kick_count=2, wall_to_wall_transfer_count=1)],
            "M2": [_ep("r0", elapsed_s=11.0, wall_segments=[350.0, 350.0],
                       effective_wall_kick_count=4, wall_to_wall_transfer_count=2)],
            "M3": [_ep("r0", elapsed_s=12.0, wall_segments=[
                {"ticks": 2, "d_net_hu": 100.0},   # <3 ticks -> ignored
                {"ticks": 10, "d_net_hu": 35.0},   # <40 HU -> ignored
                {"ticks": 15, "d_net_hu": 100.0},  # valid detour -> +3.0
            ])],
        })
        self.assertAlmostEqual(res["by_model"]["M1"]["wall_points"], 15.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M1"]["wall_kick_points"], 11.0, places=4)  # 2*3 + 5
        self.assertAlmostEqual(res["by_model"]["M2"]["wall_points"], 30.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["wall_kick_points"], 15.0, places=4)  # capped
        self.assertAlmostEqual(res["by_model"]["M3"]["wall_points"], 3.0, places=4)

    def test_hop_chain_and_smooth_high_speed_ramp(self):
        # Smooth high-speed: >0.6s at +5/s, cap +20
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, effective_hop_count=2, effective_hop_chains=[2],
                       longest_high_speed_300_raw_s=0.6)],   # 0.0
            "M2": [_ep("r0", elapsed_s=11.0, effective_hop_count=3, effective_hop_chains=[3],
                       longest_high_speed_300_raw_s=1.2)],   # 0.6 * 5 = +3.0
            "M3": [_ep("r0", elapsed_s=12.0, effective_hop_count=5, effective_hop_chains=[5],
                       longest_high_speed_300_raw_s=6.0)],   # capped +20.0
        })
        self.assertAlmostEqual(res["by_model"]["M1"]["hop_points"], 9.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["hop_points"], 17.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M3"]["hop_points"], 25.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M1"]["high_speed_points"], 0.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["high_speed_points"], 3.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M3"]["high_speed_points"], 20.0, places=4)

    def test_drop_recovery_bonus_and_idle_slow_heavy_penalty(self):
        res = score_league_round_points({
            "M_recover": [_ep("r0", elapsed_s=10.0, fast_drop_recovery_count=2, idle_or_slow_walk_s=0.5)],
            "M_sloth": [_ep("r0", elapsed_s=11.0, fast_drop_recovery_count=0,
                            idle_or_slow_walk_s=2.8, post_drop_slow_events=2)],
        })
        self.assertAlmostEqual(res["by_model"]["M_recover"]["drop_recovery_points"], 8.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M_recover"]["idle_slow_penalty"], 0.0, places=4)
        # M_sloth: (2.8 - 0.8)*5 = 10 + 2*6 = 22 -> -22.0
        self.assertAlmostEqual(res["by_model"]["M_sloth"]["idle_slow_penalty"], -22.0, places=4)

    def test_peak_speed_leaderboard_top2_relaxed_threshold(self):
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, peak_speed_xy=301.0)],
            "M2": [_ep("r0", elapsed_s=11.0, peak_speed_xy=300.0)],
            "M3": [_ep("r0", elapsed_s=12.0, peak_speed_xy=299.0)],
        })
        self.assertEqual(res["by_model"]["M1"]["peak_speed_points"], 8.0)
        self.assertEqual(res["by_model"]["M2"]["peak_speed_points"], 4.0)
        self.assertEqual(res["by_model"]["M3"]["peak_speed_points"], 0.0)
        self.assertEqual(res["per_route"][0]["peak_speed_top_models"], ["M1", "M2"])

    def test_consecutive_lag_penalties_with_combined_cap_and_reset(self):
        fast_eps = []
        slow_eps = []
        for i in range(5):
            fast_eps.append(_ep(f"r{i}", elapsed_s=8.0, mean_speed_xy=300.0))
            slow_eps.append(_ep(f"r{i}", elapsed_s=14.0, mean_speed_xy=200.0))
        fast_eps.append(_ep("r5", elapsed_s=14.0, mean_speed_xy=200.0))
        slow_eps.append(_ep("r5", elapsed_s=8.0, mean_speed_xy=300.0))

        res = score_league_round_points({"M_fast": fast_eps, "M_slow": slow_eps})
        per = res["per_route"]
        # Combined lag cap = -24 per route: [0, -11, -22, -24, -24, 0]
        expected_lag = [0.0, -11.0, -22.0, -24.0, -24.0, 0.0]
        for i in range(6):
            self.assertEqual(per[i]["by_model"]["M_slow"]["lag_streak_penalty"], expected_lag[i])
        self.assertEqual(per[5]["by_model"]["M_slow"]["slow_time_streak"], 0)
        self.assertEqual(per[5]["by_model"]["M_slow"]["slow_speed_streak"], 0)
        self.assertEqual(res["standings"][0], "M_fast")

    def test_high_speed_novel_route_exploration_grace_max_two_per_round(self):
        # 4 routes: M_explore finishes slower than M_fast on all 4 routes,
        # but maintains high speed (>=260 & >=group mean) and takes a distinct path (path_cells Jaccard >= 0.25).
        # Routes 0 & 1 -> forgiven (grace #1, #2; slow_time_streak stays 0, t_pen = 0)
        # Route 2 -> grace exhausted -> slow_time_streak = 1 (t_pen = 0)
        # Route 3 -> slow_time_streak = 2 -> t_pen = -6.0!
        fast_cells = [[0, 0], [1, 0], [2, 0], [3, 0]]
        explore_cells = [[0, 0], [1, 3], [2, 3], [3, 0]]  # Jaccard dist = 1 - 2/6 = 0.667 >= 0.25

        fast_eps = []
        explore_eps = []
        for i in range(4):
            e_fast = _ep(f"r{i}", elapsed_s=8.0, mean_speed_xy=280.0)
            e_fast["physics_60hz"]["path_cells"] = fast_cells
            fast_eps.append(e_fast)

            e_exp = _ep(f"r{i}", elapsed_s=13.0, mean_speed_xy=300.0)
            e_exp["physics_60hz"]["path_cells"] = explore_cells
            explore_eps.append(e_exp)

        res = score_league_round_points({"M_fast": fast_eps, "M_explore": explore_eps})
        per = res["per_route"]
        self.assertTrue(per[0]["by_model"]["M_explore"]["exploration_grace_triggered"])
        self.assertTrue(per[1]["by_model"]["M_explore"]["exploration_grace_triggered"])
        self.assertFalse(per[2]["by_model"]["M_explore"]["exploration_grace_triggered"])
        self.assertFalse(per[3]["by_model"]["M_explore"]["exploration_grace_triggered"])
        self.assertEqual(per[0]["by_model"]["M_explore"]["slow_time_streak"], 0)
        self.assertEqual(per[1]["by_model"]["M_explore"]["slow_time_streak"], 0)
        self.assertEqual(per[2]["by_model"]["M_explore"]["slow_time_streak"], 1)
        self.assertEqual(per[3]["by_model"]["M_explore"]["slow_time_streak"], 2)
        self.assertEqual(per[3]["by_model"]["M_explore"]["time_streak_penalty"], -6.0)
        self.assertEqual(res["by_model"]["M_explore"]["exploration_grace_used"], 2)

        # Low-speed model taking a different path does NOT qualify for exploration grace
        slow_copy = _ep("r0", elapsed_s=15.0, mean_speed_xy=180.0)
        slow_copy["physics_60hz"]["path_cells"] = explore_cells
        res_low = score_league_round_points({"M_fast": [fast_eps[0]], "M_slow": [slow_copy]})
        self.assertFalse(res_low["per_route"][0]["by_model"]["M_slow"]["exploration_grace_triggered"])

    def test_round_showcase_publishes_fastest_highest_speed_mvp_and_highlights(self):
        # M_fast wins fastest time; M_speed wins highest peak speed (detour) with 90-deg corner transfer!
        ep_fast = _ep("r0", elapsed_s=8.0, mean_speed_xy=290.0, peak_speed_xy=340.0)
        ep_fast["physics_60hz"]["highlights"] = [{
            "kind": "high_speed_sustain",
            "t_start_s": 1.0,
            "t_end_s": 2.4,
            "decision_window": [17, 48],
            "distill_weight": 4,
            "metrics": {"duration_s": 1.4, "mean_speed_xy": 325.0},
            "summary": "Sustained >=300 HU/s for 1.40s",
        }]
        ep_speed = _ep(
            "r0",
            elapsed_s=9.5,
            mean_speed_xy=320.0,
            peak_speed_xy=430.0,
            wall_segments=[300.0],
            effective_wall_kick_count=2,
            wall_to_wall_transfer_count=1,
        )
        ep_speed["physics_60hz"]["highlights"] = [{
            "kind": "corner_wall_chain_90deg",
            "t_start_s": 2.0,
            "t_end_s": 2.6,
            "decision_window": [37, 52],
            "distill_weight": 6,
            "metrics": {"wall_angle_deg": 90.0, "mean_speed_xy": 360.0},
            "summary": "No-ground 90-deg corner wall transfer at mean 360 HU/s",
        }]

        res = score_league_round_points({"M_fast": [ep_fast], "M_speed": [ep_speed]})
        sc = res["round_showcase"][0]
        self.assertEqual(sc["fastest"]["model"], "M_fast")
        self.assertEqual(sc["highest_speed"]["model"], "M_speed")
        self.assertEqual(sc["points_mvp"]["model"], "M_speed")
        # Teaching highlights sorted by distill_weight descending (90-deg transfer x6 first)
        self.assertEqual(len(sc["teaching_highlights"]), 2)
        self.assertEqual(sc["teaching_highlights"][0]["kind"], "corner_wall_chain_90deg")
        self.assertEqual(sc["teaching_highlights"][0]["source_model"], "M_speed")
        self.assertEqual(sc["teaching_highlights"][1]["kind"], "high_speed_sustain")
        self.assertEqual(sc["teaching_highlights"][1]["source_model"], "M_fast")

    def test_60hz_highlight_detectors_on_double_wall_and_90deg_corner_transfer(self):
        # 1. Real rollout on double_wall must extract real highlights with action summaries
        bundle = make_course("double_wall", seed=0)
        ep, _, _, _ = rollout_episode(
            bundle,
            lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=0,
            enable_physics_instrumentation=True,
        )
        self.assertTrue(ep["completed"])
        hls = ep["physics_60hz"]["highlights"]
        self.assertGreater(len(hls), 0)
        kinds = {h["kind"] for h in hls}
        self.assertTrue(kinds & {"speed_surge", "high_speed_sustain", "wall_kick_leap"})
        for h in hls:
            self.assertIn("decision_window", h)
            self.assertIn("action_summary", h)
            self.assertGreaterEqual(h["distill_weight"], 4)

        # 2. Direct synthetic check for airborne 90-deg orthogonal wall transfer
        import numpy as np
        from types import SimpleNamespace
        from training.physics_instrumentation import PhysicsStepInstrumentation

        fake_wp = SimpleNamespace(pos=(500.0, 500.0, 0.0))
        fake_env = SimpleNamespace(
            arena=SimpleNamespace(
                cfg={"hz": 60.0},
                feet=np.array([0.0, 0.0, 64.0]),
                vel=np.array([320.0, 0.0, 0.0]),
                in_slide=False,
                wall_normal=np.array([0.0, 1.0, 0.0]),
            ),
            referee=SimpleNamespace(active_waypoint=fake_wp),
            _grounded=False,
            _query_grounded=lambda: False,
            _step_count=10,
            _last_action=SimpleNamespace(
                forward=1, right=0, yaw_delta_deg=10.0, jump=True, crouch=False, sprint=True, wall_intent="auto"
            ),
            yaw_deg=0.0,
        )
        inst = PhysicsStepInstrumentation(fake_env)
        # Wall 1 ticks
        for i in range(4):
            fake_env.arena.feet = np.array([10.0 * (i + 1), 0.0, 64.0])
            inst.on_tick(fake_env, i % 3, ())
        # Detach airborne with kick
        fake_env.arena.wall_normal = None
        fake_env._step_count = 11
        fake_env.arena.feet = np.array([60.0, 20.0, 68.0])
        fake_env.arena.vel = np.array([240.0, 240.0, 20.0])
        inst.on_tick(fake_env, 0, ("kick",))
        # Re-attach to perpendicular 90-deg wall without landing!
        fake_env.arena.wall_normal = np.array([1.0, 0.0, 0.0])
        fake_env._step_count = 12
        fake_env.arena.feet = np.array([80.0, 50.0, 68.0])
        fake_env.arena.vel = np.array([0.0, 330.0, 0.0])
        inst.on_tick(fake_env, 1, ())
        summary = inst.finalize()
        self.assertEqual(summary["corner_wall_90deg_transfers"], 1)
        c90 = [h for h in summary["highlights"] if h["kind"] == "corner_wall_chain_90deg"]
        self.assertEqual(len(c90), 1)
        self.assertAlmostEqual(c90[0]["metrics"]["wall_angle_deg"], 90.0, places=1)
        self.assertEqual(c90[0]["distill_weight"], 6)

    def test_end_to_end_integration_with_60hz_rollout(self):
        bundle = make_course("wall_corridor", seed=0)
        ep_scripted, _, _, _ = rollout_episode(
            bundle,
            lambda o: scripted_pilot_policy(o, use_stim=False),
            seed=0,
            enable_physics_instrumentation=True,
        )
        ep_scripted["time_limit"] = float(bundle.route.time_limit)
        ep_idle = _ep(
            bundle.route.name,
            completed=False,
            fell=False,
            elapsed_s=float(bundle.route.time_limit),
            time_limit=float(bundle.route.time_limit),
            mean_speed_xy=10.0,
            idle_or_slow_walk_s=5.0,
        )
        res = score_league_round_points({"scripted": [ep_scripted], "idle": [ep_idle]})
        self.assertEqual(res["standings"][0], "scripted")
        self.assertGreater(res["by_model"]["scripted"]["wall_points"], 0.0)
        self.assertEqual(res["by_model"]["scripted"]["rank_points"], 25.0)
        self.assertEqual(res["by_model"]["idle"]["rank_points"], -15.0)
        self.assertEqual(res["by_model"]["idle"]["idle_slow_penalty"], -21.0)


if __name__ == "__main__":
    unittest.main()
