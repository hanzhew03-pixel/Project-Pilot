"""Unit tests for D-057 points-based multi-model league scorer (docs/POINTS_LEAGUE_SPEC.md)."""
import unittest

from training.baselines import scripted_pilot_policy
from training.basic_pilot_v1 import rollout_episode
from training.points_league import PointsLeagueConfig, score_league_round_points
from training.routes import make_course


def _ep(
    course="r0",
    *,
    completed=True,
    fell=False,
    elapsed_s=10.0,
    time_limit=30.0,
    mean_speed_xy=250.0,
    forward_peak_speed_xy=300.0,
    wall_segments=(),
    effective_hop_count=0,
    effective_hop_chains=(),
    longest_high_speed_300_progress_s=0.0,
):
    return {
        "course": course,
        "completed": completed,
        "fell": fell,
        "elapsed_s": elapsed_s,
        "time_limit": time_limit,
        "mean_speed_xy": mean_speed_xy,
        "physics_60hz": {
            "wall_segments_progress_net_hu": list(wall_segments),
            "effective_hop_count": effective_hop_count,
            "effective_hop_chains": list(effective_hop_chains),
            "longest_high_speed_300_progress_s": longest_high_speed_300_progress_s,
            "forward_peak_speed_xy": forward_peak_speed_xy,
        },
    }


class TestPointsLeagueScorer(unittest.TestCase):
    def test_placement_and_incomplete_fall_penalties_and_anti_farming(self):
        # M4 fails/falls with huge fake movement stats -> MUST get 0 action points!
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=8.0, mean_speed_xy=300.0, forward_peak_speed_xy=340.0)],
            "M2": [_ep("r0", elapsed_s=9.0, mean_speed_xy=280.0, forward_peak_speed_xy=330.0)],
            "M3": [_ep("r0", completed=False, fell=False, elapsed_s=30.0, mean_speed_xy=100.0,
                       forward_peak_speed_xy=500.0, wall_segments=[300.0],
                       effective_hop_count=6, effective_hop_chains=[4],
                       longest_high_speed_300_progress_s=5.0)],
            "M4": [_ep("r0", completed=False, fell=True, elapsed_s=5.0, mean_speed_xy=200.0,
                       forward_peak_speed_xy=600.0, wall_segments=[300.0],
                       effective_hop_count=6, effective_hop_chains=[4],
                       longest_high_speed_300_progress_s=5.0)],
        })
        bm = res["by_model"]
        self.assertEqual(bm["M1"]["rank_points"], 25.0)
        self.assertEqual(bm["M2"]["rank_points"], 16.0)
        self.assertEqual(bm["M3"]["rank_points"], -15.0)
        self.assertEqual(bm["M4"]["rank_points"], -20.0)
        # Anti-farming: incomplete & fallen get strictly 0 action points
        for m in ("M3", "M4"):
            self.assertEqual(bm[m]["wall_points"], 0.0)
            self.assertEqual(bm[m]["hop_points"], 0.0)
            self.assertEqual(bm[m]["high_speed_points"], 0.0)
            self.assertEqual(bm[m]["peak_speed_points"], 0.0)
        # Peak speed leaderboard among completed (M1=340 -> #1 +8, M2=330 -> #2 +4)
        self.assertEqual(bm["M1"]["peak_speed_points"], 8.0)
        self.assertEqual(bm["M2"]["peak_speed_points"], 4.0)

    def test_progressive_wall_bonus_and_anti_backtrack_filters(self):
        # Spec example: single 300 HU segment -> 0.03*300 + 0.04*(300-150) = 9 + 6 = 15.0
        # Cap test: two 350 HU segments -> 2*(10.5+8.0)=37.0 -> capped at 30.0
        # Filter test: <3 ticks, <40 HU, or <=0 progress must be ignored
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, wall_segments=[300.0])],
            "M2": [_ep("r0", elapsed_s=11.0, wall_segments=[350.0, 350.0])],
            "M3": [_ep("r0", elapsed_s=12.0, wall_segments=[
                {"ticks": 2, "d_net_hu": 100.0, "net_progress_hu": 80.0},   # <3 ticks
                {"ticks": 10, "d_net_hu": 35.0, "net_progress_hu": 30.0},   # <40 HU
                {"ticks": 20, "d_net_hu": 200.0, "net_progress_hu": 0.0},   # no forward progress
                {"ticks": 15, "d_net_hu": 100.0, "net_progress_hu": 60.0},  # valid -> 3.0
            ])],
        })
        self.assertAlmostEqual(res["by_model"]["M1"]["wall_points"], 15.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["wall_points"], 30.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M3"]["wall_points"], 3.0, places=4)

    def test_hop_chain_bonus_and_cap(self):
        # M1: 2 hops, 2-chain -> 2*3 + 3 = 9.0
        # M2: 3 hops, 3-chain -> 3*3 + (3 + 5) = 17.0
        # M3: 5 hops, 5-chain -> 5*3 + (3 + 15) = 33.0 -> capped at 25.0
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, effective_hop_count=2, effective_hop_chains=[2])],
            "M2": [_ep("r0", elapsed_s=11.0, effective_hop_count=3, effective_hop_chains=[3])],
            "M3": [_ep("r0", elapsed_s=12.0, effective_hop_count=5, effective_hop_chains=[5])],
        })
        self.assertAlmostEqual(res["by_model"]["M1"]["hop_points"], 9.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["hop_points"], 17.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M3"]["hop_points"], 25.0, places=4)

    def test_sustained_high_speed_bonus_and_cap(self):
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, longest_high_speed_300_progress_s=1.4)],   # 0.0
            "M2": [_ep("r0", elapsed_s=11.0, longest_high_speed_300_progress_s=1.5)],   # +2.5
            "M3": [_ep("r0", elapsed_s=12.0, longest_high_speed_300_progress_s=2.6)],   # 3 steps -> +7.5
            "M4": [_ep("r0", elapsed_s=13.0, longest_high_speed_300_progress_s=7.0)],   # capped +20.0
        })
        self.assertAlmostEqual(res["by_model"]["M1"]["high_speed_points"], 0.0, places=4)
        self.assertAlmostEqual(res["by_model"]["M2"]["high_speed_points"], 2.5, places=4)
        self.assertAlmostEqual(res["by_model"]["M3"]["high_speed_points"], 7.5, places=4)
        self.assertAlmostEqual(res["by_model"]["M4"]["high_speed_points"], 20.0, places=4)

    def test_peak_speed_leaderboard_top2_relaxed_threshold(self):
        # Relaxed threshold: even a small 1 HU/s lead awards #1 +8 and #2 +4, #3 gets 0
        res = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, forward_peak_speed_xy=301.0)],
            "M2": [_ep("r0", elapsed_s=11.0, forward_peak_speed_xy=300.0)],
            "M3": [_ep("r0", elapsed_s=12.0, forward_peak_speed_xy=299.0)],
        })
        self.assertEqual(res["by_model"]["M1"]["peak_speed_points"], 8.0)
        self.assertEqual(res["by_model"]["M2"]["peak_speed_points"], 4.0)
        self.assertEqual(res["by_model"]["M3"]["peak_speed_points"], 0.0)
        self.assertEqual(res["per_route"][0]["peak_speed_top_models"], ["M1", "M2"])

        # Tie at top breaks deterministically by faster elapsed_s so both #1 (+8) and #2 (+4) still award
        res_tie = score_league_round_points({
            "M1": [_ep("r0", elapsed_s=10.0, forward_peak_speed_xy=350.0)],
            "M2": [_ep("r0", elapsed_s=11.0, forward_peak_speed_xy=350.0)],
            "M3": [_ep("r0", elapsed_s=12.0, forward_peak_speed_xy=300.0)],
        })
        self.assertEqual(res_tie["by_model"]["M1"]["peak_speed_points"], 8.0)
        self.assertEqual(res_tie["by_model"]["M2"]["peak_speed_points"], 4.0)
        self.assertEqual(res_tie["by_model"]["M3"]["peak_speed_points"], 0.0)

    def test_consecutive_slow_time_and_slow_speed_penalties_with_cap_and_reset(self):
        # 6 routes: M_slow is slower & lower speed on routes 0..4 (streak 1..5 -> pen 0,-6,-12,-18,-24 & 0,-5,-10,-15,-20)
        # then fast on route 5 -> both streaks reset to 0!
        fast_eps = []
        slow_eps = []
        for i in range(5):
            fast_eps.append(_ep(f"r{i}", elapsed_s=8.0, mean_speed_xy=300.0))
            slow_eps.append(_ep(f"r{i}", elapsed_s=14.0, mean_speed_xy=200.0))
        fast_eps.append(_ep("r5", elapsed_s=14.0, mean_speed_xy=200.0))
        slow_eps.append(_ep("r5", elapsed_s=8.0, mean_speed_xy=300.0))

        res = score_league_round_points({"M_fast": fast_eps, "M_slow": slow_eps})
        per = res["per_route"]
        expected_t_pen = [0.0, -6.0, -12.0, -18.0, -24.0, 0.0]
        expected_s_pen = [0.0, -5.0, -10.0, -15.0, -20.0, 0.0]
        for i in range(6):
            self.assertEqual(per[i]["by_model"]["M_slow"]["time_streak_penalty"], expected_t_pen[i])
            self.assertEqual(per[i]["by_model"]["M_slow"]["speed_streak_penalty"], expected_s_pen[i])
        self.assertEqual(per[5]["by_model"]["M_slow"]["slow_time_streak"], 0)
        self.assertEqual(per[5]["by_model"]["M_slow"]["slow_speed_streak"], 0)
        self.assertEqual(res["by_model"]["M_slow"]["time_streak_penalty"], -60.0)
        self.assertEqual(res["by_model"]["M_slow"]["speed_streak_penalty"], -50.0)
        self.assertEqual(res["standings"][0], "M_fast")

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
        )
        res = score_league_round_points({"scripted": [ep_scripted], "idle": [ep_idle]})
        self.assertEqual(res["standings"][0], "scripted")
        self.assertGreater(res["by_model"]["scripted"]["wall_points"], 0.0)
        self.assertEqual(res["by_model"]["scripted"]["rank_points"], 25.0)
        self.assertEqual(res["by_model"]["idle"]["rank_points"], -15.0)
        self.assertEqual(res["by_model"]["idle"]["wall_points"], 0.0)


if __name__ == "__main__":
    unittest.main()
