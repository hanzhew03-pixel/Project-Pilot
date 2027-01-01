"""D-057 Points-Based Multi-Model Competitive League Scorer.

Pure-function implementation of docs/POINTS_LEAGUE_SPEC.md:
- Tactical mobility & detour-friendly: rewards creative wall-running, wall-kicks,
  wall-to-wall transfers, bunny-hop chains, sustained high speed, peak speed, and
  fast post-drop speed recovery on completed runs (D-040 completion prerequisite).
- Progressive fall penalty across a round: 1st fall is forgiven (0 extra fall
  penalty, only standard incomplete -15); 2nd+ falls escalate (-8 * (k - 1), cap -32).
- Heavy idle / slow ground-walk penalty (especially after dropping from height).
- Cross-route consecutive slow-time / slow-speed streak penalties with combined cap
  so exploratory mutants are not prematurely eliminated.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PointsLeagueConfig:
    """Configuration matching docs/POINTS_LEAGUE_SPEC.md (D-057 proposal)."""

    rank_points: tuple[float, ...] = (25.0, 16.0, 10.0, 5.0)
    incomplete_penalty: float = -15.0
    # Progressive per-round fall penalty: 1st fall = 0 extra, 2nd = -8, 3rd = -16, cap -32
    fall_grace_count: int = 1
    fall_penalty_step: float = 8.0
    fall_penalty_cap: float = 32.0

    # 60 Hz continuous same-wall net displacement (detour-friendly)
    wall_min_ticks: int = 3
    wall_min_net_hu: float = 40.0
    wall_base_pts_per_hu: float = 0.03
    wall_long_threshold_hu: float = 150.0
    wall_long_extra_pts_per_hu: float = 0.04
    wall_max_points: float = 30.0

    # Wall-kick & wall-to-wall transfer bonus
    wall_kick_pts: float = 3.0
    wall_transfer_pts: float = 5.0
    wall_kick_max_points: float = 15.0

    # High-speed slide-hop & timely bunny-hop chain bonus
    hop_pts_each: float = 3.0
    hop_chain2_bonus: float = 3.0
    hop_chain3plus_step_bonus: float = 5.0
    hop_max_points: float = 25.0

    # Smooth sustained high-speed (>= 300 HU/s) ramp
    high_speed_threshold_s: float = 0.6
    high_speed_pts_per_s: float = 5.0
    high_speed_max_points: float = 20.0

    # Relaxed peak-speed leaderboard (1st +8, 2nd +4)
    peak_speed_rank_points: tuple[float, ...] = (8.0, 4.0)
    peak_speed_min_speed_xy: float = 0.0

    # Post-drop immediate speed recovery bonus
    drop_recovery_pts: float = 4.0
    drop_recovery_max_points: float = 12.0

    # Idle / low-speed ground-walk heavy penalty
    idle_grace_s: float = 0.8
    idle_penalty_per_s: float = 5.0
    post_drop_slow_event_penalty: float = 6.0
    idle_penalty_cap: float = 24.0

    # Cross-route consecutive lag penalties (with combined cap)
    slow_time_penalty_step: float = 6.0
    slow_time_penalty_cap: float = 24.0
    slow_speed_penalty_step: float = 5.0
    slow_speed_penalty_cap: float = 20.0
    combined_lag_penalty_cap: float = 24.0

    # High-speed novel-route exploration grace (max 2 per round)
    exploration_grace_max_per_round: int = 2
    exploration_grace_min_speed_xy: float = 260.0
    exploration_grace_min_novelty: float = 0.25

    default_time_limit_s: float = 30.0


def _extract_valid_wall_segments(ep: dict, cfg: PointsLeagueConfig) -> list[float]:
    """Extract valid 60 Hz continuous net wall-run displacements (HU, detour-friendly)."""
    p60 = ep.get("physics_60hz") or {}
    if "wall_segments_net_hu" in p60:
        raw = p60["wall_segments_net_hu"]
    elif "wall_segments_progress_net_hu" in p60:
        raw = p60["wall_segments_progress_net_hu"]
    else:
        raw = ep.get("wall_segments_net_hu", ep.get("wall_segments_progress_net_hu", ()))
    out: list[float] = []
    for item in raw or ():
        if isinstance(item, dict):
            ticks = int(item.get("ticks", 0))
            d_net = float(item.get("d_net_hu", 0.0))
            if ticks >= cfg.wall_min_ticks and d_net >= cfg.wall_min_net_hu:
                out.append(d_net)
        else:
            d_net = float(item)
            if d_net >= cfg.wall_min_net_hu:
                out.append(d_net)
    return out


def _score_wall_points(ep: dict, cfg: PointsLeagueConfig) -> float:
    segs = _extract_valid_wall_segments(ep, cfg)
    pts = 0.0
    for d in segs:
        pts += cfg.wall_base_pts_per_hu * d
        if d > cfg.wall_long_threshold_hu:
            pts += cfg.wall_long_extra_pts_per_hu * (d - cfg.wall_long_threshold_hu)
    return min(cfg.wall_max_points, pts)


def _score_wall_kick_points(ep: dict, cfg: PointsLeagueConfig) -> float:
    p60 = ep.get("physics_60hz") or {}
    kicks = int(p60.get("effective_wall_kick_count", ep.get("effective_wall_kick_count", 0)))
    transfers = int(p60.get("wall_to_wall_transfer_count", ep.get("wall_to_wall_transfer_count", 0)))
    raw = cfg.wall_kick_pts * float(max(0, kicks)) + cfg.wall_transfer_pts * float(max(0, transfers))
    return min(cfg.wall_kick_max_points, raw)


def _chain_bonus(length: int, cfg: PointsLeagueConfig) -> float:
    if length < 2:
        return 0.0
    if length == 2:
        return cfg.hop_chain2_bonus
    return cfg.hop_chain2_bonus + cfg.hop_chain3plus_step_bonus * float(length - 2)


def _score_hop_points(ep: dict, cfg: PointsLeagueConfig) -> float:
    p60 = ep.get("physics_60hz") or {}
    if "effective_hop_count" in p60:
        hop_count = int(p60["effective_hop_count"])
    elif "effective_hop_count" in ep:
        hop_count = int(ep["effective_hop_count"])
    else:
        hop_count = int(ep.get("high_speed_slide_hop_count", 0)) + int(ep.get("valid_bhop_count", 0))

    if "effective_hop_chains" in p60:
        chains = [int(c) for c in p60["effective_hop_chains"] if int(c) >= 2]
    elif "effective_hop_chains" in ep:
        chains = [int(c) for c in ep["effective_hop_chains"] if int(c) >= 2]
    else:
        max_chain = max(
            int(p60.get("max_effective_bhop_chain", ep.get("max_effective_bhop_chain", 0))),
            int(p60.get("max_slide_bhop_chain", ep.get("max_slide_bhop_chain", 0))),
            int(p60.get("max_plain_bhop_chain", ep.get("max_plain_bhop_chain", 0))),
        )
        chains = [max_chain] if max_chain >= 2 else []

    raw = cfg.hop_pts_each * float(max(0, hop_count)) + sum(_chain_bonus(c, cfg) for c in chains)
    return min(cfg.hop_max_points, raw)


def _score_high_speed_points(ep: dict, cfg: PointsLeagueConfig) -> float:
    p60 = ep.get("physics_60hz") or {}
    if "longest_high_speed_300_raw_s" in p60:
        streak_s = float(p60["longest_high_speed_300_raw_s"])
    elif "longest_high_speed_300_progress_s" in p60:
        streak_s = float(p60["longest_high_speed_300_progress_s"])
    else:
        streak_s = float(
            ep.get(
                "longest_high_speed_300_raw_s",
                ep.get("longest_high_speed_streak_s", ep.get("longest_high_speed_300_progress_s", 0.0)),
            )
        )
    excess = max(0.0, streak_s - cfg.high_speed_threshold_s)
    if excess <= 0.0:
        return 0.0
    return min(cfg.high_speed_max_points, cfg.high_speed_pts_per_s * excess)


def _score_drop_recovery_points(ep: dict, cfg: PointsLeagueConfig) -> float:
    p60 = ep.get("physics_60hz") or {}
    cnt = int(p60.get("fast_drop_recovery_count", ep.get("fast_drop_recovery_count", 0)))
    return min(cfg.drop_recovery_max_points, cfg.drop_recovery_pts * float(max(0, cnt)))


def _score_idle_slow_penalty(ep: dict, cfg: PointsLeagueConfig) -> float:
    p60 = ep.get("physics_60hz") or {}
    idle_s = max(0.0, float(p60.get("idle_or_slow_walk_s", ep.get("idle_or_slow_walk_s", 0.0))))
    post_drop_slow = max(0, int(p60.get("post_drop_slow_events", ep.get("post_drop_slow_events", 0))))
    excess_s = max(0.0, idle_s - cfg.idle_grace_s)
    raw = cfg.idle_penalty_per_s * excess_s + cfg.post_drop_slow_event_penalty * float(post_drop_slow)
    return -min(cfg.idle_penalty_cap, raw)


def _extract_peak_speed(ep: dict) -> float:
    p60 = ep.get("physics_60hz") or {}
    if "peak_speed_xy_60hz" in p60:
        return float(p60["peak_speed_xy_60hz"])
    if "forward_peak_speed_xy" in p60:
        return float(p60["forward_peak_speed_xy"])
    return float(ep.get("peak_speed_xy", ep.get("forward_peak_speed_xy", 0.0)))


def _extract_path_cells(ep: dict) -> set[tuple[int, int]]:
    p60 = ep.get("physics_60hz") or {}
    raw = p60.get("path_cells", ep.get("path_cells"))
    if not raw:
        return set()
    return {(int(c[0]), int(c[1])) for c in raw}


def _compute_route_novelty(model: str, route_eps: dict[str, dict]) -> float:
    """Measure how distinct ``model``'s trajectory is from peers on the same route in [0, 1]."""
    ep = route_eps[model]
    if "route_novelty" in ep:
        return max(0.0, min(1.0, float(ep["route_novelty"])))
    if bool(ep.get("is_novel_route", False)):
        return 1.0

    my_cells = _extract_path_cells(ep)
    if my_cells:
        peer_dists = []
        for other, oep in route_eps.items():
            if other == model:
                continue
            ocells = _extract_path_cells(oep)
            if not ocells:
                continue
            union_sz = len(my_cells | ocells)
            if union_sz > 0:
                peer_dists.append(1.0 - (len(my_cells & ocells) / float(union_sz)))
        if peer_dists:
            return min(peer_dists)

    my_travel = float(ep.get("total_xy_travel_hu", 0.0))
    peer_travels = [
        float(oep.get("total_xy_travel_hu", 0.0))
        for other, oep in route_eps.items()
        if other != model and float(oep.get("total_xy_travel_hu", 0.0)) > 0.0
    ]
    if my_travel > 0.0 and peer_travels:
        ref = min(peer_travels)
        if my_travel > ref:
            return min(1.0, (my_travel - ref) / max(ref, 1e-6))
    return 0.0


def _extract_highlights(ep: dict) -> list[dict]:
    p60 = ep.get("physics_60hz") or {}
    raw = p60.get("highlights", ep.get("highlights", ()))
    return [dict(h) for h in raw] if raw else []


def _build_route_showcase(
    course_name: str,
    route_eps: dict[str, dict],
    route_breakdown: dict[str, dict],
    completed_models: list[tuple],
    peak_top_models: list[str],
    peak_speeds: dict[str, float],
) -> dict:
    """Publish Fastest, Highest-Speed, and Points-MVP showcase cases + teaching highlights."""
    if not completed_models:
        return {
            "course": course_name,
            "fastest": None,
            "highest_speed": None,
            "points_mvp": None,
            "teaching_highlights": [],
        }

    fastest_m = completed_models[0][2]
    highest_speed_m = peak_top_models[0] if peak_top_models else fastest_m
    mvp_m = max(
        (m for _, _, m in completed_models),
        key=lambda m: (route_breakdown[m]["route_total_points"], -route_eps[m].get("elapsed_s", 0.0), m),
    )

    def _entry(m: str, role: str) -> dict:
        ep = route_eps[m]
        rb = route_breakdown[m]
        return {
            "role": role,
            "model": m,
            "elapsed_s": round(float(ep.get("elapsed_s", 0.0)), 3),
            "mean_speed_xy": round(float(ep.get("mean_speed_xy", 0.0)), 2),
            "peak_speed_xy": round(float(peak_speeds[m]), 2),
            "route_total_points": rb["route_total_points"],
            "route_novelty": rb["route_novelty"],
            "highlights": _extract_highlights(ep),
        }

    fastest = _entry(fastest_m, "fastest")
    highest_speed = _entry(highest_speed_m, "highest_speed")
    points_mvp = _entry(mvp_m, "points_mvp")

    # Merge deduplicated teaching highlights from the 3 showcase cases
    teaching = []
    seen_keys = set()
    for case in (points_mvp, highest_speed, fastest):
        for h in case["highlights"]:
            key = (case["model"], h.get("kind"), tuple(h.get("decision_window", ())))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            item = dict(h)
            item["source_model"] = case["model"]
            item["source_role"] = case["role"]
            teaching.append(item)
    teaching.sort(key=lambda h: (-int(h.get("distill_weight", 1)), float(h.get("t_start_s", 0.0))))

    return {
        "course": course_name,
        "fastest": fastest,
        "highest_speed": highest_speed,
        "points_mvp": points_mvp,
        "teaching_highlights": teaching,
    }


def score_league_round_points(
    round_episodes_by_model: dict[str, list[dict]],
    cfg: PointsLeagueConfig = PointsLeagueConfig(),
) -> dict:
    """Settle a full multi-model league round on a fixed route sequence (pure function)."""
    if not round_episodes_by_model:
        raise ValueError("round_episodes_by_model must be non-empty")

    models = sorted(round_episodes_by_model.keys())
    route_counts = {len(round_episodes_by_model[m]) for m in models}
    if len(route_counts) != 1:
        raise ValueError("all models must have the exact same number of route episodes")
    num_routes = next(iter(route_counts))
    if num_routes < 1:
        raise ValueError("each model must have at least 1 route episode")

    slow_time_streak = {m: 0 for m in models}
    slow_speed_streak = {m: 0 for m in models}
    round_fall_count = {m: 0 for m in models}
    exploration_grace_used = {m: 0 for m in models}

    totals = {
        m: {
            "total_points": 0.0,
            "rank_points": 0.0,
            "fall_extra_penalty": 0.0,
            "wall_points": 0.0,
            "wall_kick_points": 0.0,
            "hop_points": 0.0,
            "high_speed_points": 0.0,
            "peak_speed_points": 0.0,
            "drop_recovery_points": 0.0,
            "idle_slow_penalty": 0.0,
            "time_streak_penalty": 0.0,
            "speed_streak_penalty": 0.0,
            "lag_streak_penalty": 0.0,
            "completed_count": 0,
            "fall_count": 0,
            "exploration_grace_used": 0,
            "max_slow_time_streak": 0,
            "max_slow_speed_streak": 0,
        }
        for m in models
    }
    per_route_results: list[dict] = []

    for r_idx in range(num_routes):
        route_eps = {m: round_episodes_by_model[m][r_idx] for m in models}
        course_names = {ep.get("course") for ep in route_eps.values() if ep.get("course") is not None}
        if len(course_names) > 1:
            raise ValueError(f"mismatched course names at route index {r_idx}: {sorted(course_names)}")
        course_name = next(iter(course_names)) if course_names else f"route_{r_idx:02d}"

        completed_models = []
        time_for_mean = {}
        speed_for_mean = {}
        peak_speeds = {}

        for m in models:
            ep = route_eps[m]
            comp = bool(ep.get("completed", False))
            fell = bool(ep.get("fell", False))
            tlim = float(ep.get("time_limit", cfg.default_time_limit_s))
            elapsed = float(ep.get("elapsed_s", tlim))
            mean_spd = float(ep.get("mean_speed_xy", 0.0))
            peak_spd = _extract_peak_speed(ep)

            valid_comp = comp and (not fell)
            time_for_mean[m] = elapsed if valid_comp else tlim
            speed_for_mean[m] = mean_spd
            peak_speeds[m] = peak_spd
            if valid_comp:
                completed_models.append((elapsed, -mean_spd, m))

        group_mean_time_s = sum(time_for_mean.values()) / float(len(models))
        group_mean_speed_xy = sum(speed_for_mean.values()) / float(len(models))

        completed_models.sort()
        rank_map = {m: idx for idx, (_, _, m) in enumerate(completed_models)}

        # Peak-speed leaderboard among completed fall-free models (1st +8, 2nd +4; relaxed)
        peak_rank_points_map: dict[str, float] = {}
        peak_top_models: list[str] = []
        if completed_models:
            comp_peaks = [
                (-peak_speeds[m], elapsed, m)
                for elapsed, _, m in completed_models
                if peak_speeds[m] > cfg.peak_speed_min_speed_xy
            ]
            comp_peaks.sort()
            for idx, (_, _, m) in enumerate(comp_peaks):
                if idx < len(cfg.peak_speed_rank_points):
                    peak_rank_points_map[m] = float(cfg.peak_speed_rank_points[idx])
                    peak_top_models.append(m)
        peak_winner = peak_top_models[0] if peak_top_models else None

        route_breakdown = {}
        for m in models:
            ep = route_eps[m]
            comp = bool(ep.get("completed", False))
            fell = bool(ep.get("fell", False))
            valid_comp = comp and (not fell)

            fall_extra = 0.0
            if valid_comp:
                rk = rank_map[m]
                r_pts = cfg.rank_points[rk] if rk < len(cfg.rank_points) else 0.0
                w_pts = _score_wall_points(ep, cfg)
                wk_pts = _score_wall_kick_points(ep, cfg)
                h_pts = _score_hop_points(ep, cfg)
                hs_pts = _score_high_speed_points(ep, cfg)
                pk_pts = peak_rank_points_map.get(m, 0.0)
                dr_pts = _score_drop_recovery_points(ep, cfg)
                totals[m]["completed_count"] += 1
            else:
                r_pts = cfg.incomplete_penalty
                if fell:
                    round_fall_count[m] += 1
                    totals[m]["fall_count"] += 1
                    if round_fall_count[m] > cfg.fall_grace_count:
                        excess_falls = round_fall_count[m] - cfg.fall_grace_count
                        fall_extra = -min(cfg.fall_penalty_cap, cfg.fall_penalty_step * float(excess_falls))
                w_pts = 0.0
                wk_pts = 0.0
                h_pts = 0.0
                hs_pts = 0.0
                pk_pts = 0.0
                dr_pts = 0.0

            idle_pen = _score_idle_slow_penalty(ep, cfg)

            # High-speed novel-route exploration grace (max cfg.exploration_grace_max_per_round per round)
            novelty = _compute_route_novelty(m, route_eps)
            is_slow_time = (not valid_comp) or (time_for_mean[m] > group_mean_time_s + 1e-9)
            grace_triggered = (
                valid_comp
                and is_slow_time
                and exploration_grace_used[m] < cfg.exploration_grace_max_per_round
                and speed_for_mean[m] >= max(cfg.exploration_grace_min_speed_xy, group_mean_speed_xy) - 1e-9
                and novelty >= cfg.exploration_grace_min_novelty - 1e-9
            )
            if grace_triggered:
                exploration_grace_used[m] += 1
                totals[m]["exploration_grace_used"] += 1
                t_pen = 0.0
            else:
                if is_slow_time:
                    slow_time_streak[m] += 1
                else:
                    slow_time_streak[m] = 0
                if slow_time_streak[m] >= 2:
                    t_pen = -min(cfg.slow_time_penalty_cap, cfg.slow_time_penalty_step * float(slow_time_streak[m] - 1))
                else:
                    t_pen = 0.0

            # Consecutive slow-speed streak penalty
            if speed_for_mean[m] < group_mean_speed_xy - 1e-9:
                slow_speed_streak[m] += 1
            else:
                slow_speed_streak[m] = 0
            if slow_speed_streak[m] >= 2:
                s_pen = -min(cfg.slow_speed_penalty_cap, cfg.slow_speed_penalty_step * float(slow_speed_streak[m] - 1))
            else:
                s_pen = 0.0

            lag_pen = max(-cfg.combined_lag_penalty_cap, t_pen + s_pen)

            route_total = (
                r_pts
                + fall_extra
                + w_pts
                + wk_pts
                + h_pts
                + hs_pts
                + pk_pts
                + dr_pts
                + idle_pen
                + lag_pen
            )

            totals[m]["rank_points"] += r_pts
            totals[m]["fall_extra_penalty"] += fall_extra
            totals[m]["wall_points"] += w_pts
            totals[m]["wall_kick_points"] += wk_pts
            totals[m]["hop_points"] += h_pts
            totals[m]["high_speed_points"] += hs_pts
            totals[m]["peak_speed_points"] += pk_pts
            totals[m]["drop_recovery_points"] += dr_pts
            totals[m]["idle_slow_penalty"] += idle_pen
            totals[m]["time_streak_penalty"] += t_pen
            totals[m]["speed_streak_penalty"] += s_pen
            totals[m]["lag_streak_penalty"] += lag_pen
            totals[m]["total_points"] += route_total
            totals[m]["max_slow_time_streak"] = max(totals[m]["max_slow_time_streak"], slow_time_streak[m])
            totals[m]["max_slow_speed_streak"] = max(totals[m]["max_slow_speed_streak"], slow_speed_streak[m])

            route_breakdown[m] = {
                "completed": valid_comp,
                "fell": fell,
                "round_fall_count": round_fall_count[m],
                "rank": (rank_map[m] + 1) if valid_comp else None,
                "rank_points": round(r_pts, 4),
                "fall_extra_penalty": round(fall_extra, 4),
                "wall_points": round(w_pts, 4),
                "wall_kick_points": round(wk_pts, 4),
                "hop_points": round(h_pts, 4),
                "high_speed_points": round(hs_pts, 4),
                "peak_speed_points": round(pk_pts, 4),
                "drop_recovery_points": round(dr_pts, 4),
                "idle_slow_penalty": round(idle_pen, 4),
                "route_novelty": round(novelty, 4),
                "exploration_grace_triggered": grace_triggered,
                "exploration_grace_used": exploration_grace_used[m],
                "slow_time_streak": slow_time_streak[m],
                "time_streak_penalty": round(t_pen, 4),
                "slow_speed_streak": slow_speed_streak[m],
                "speed_streak_penalty": round(s_pen, 4),
                "lag_streak_penalty": round(lag_pen, 4),
                "route_total_points": round(route_total, 4),
            }

        showcase = _build_route_showcase(
            course_name,
            route_eps,
            route_breakdown,
            completed_models,
            peak_top_models,
            peak_speeds,
        )
        per_route_results.append({
            "route_index": r_idx,
            "course": course_name,
            "group_mean_time_s": round(group_mean_time_s, 4),
            "group_mean_speed_xy": round(group_mean_speed_xy, 4),
            "peak_speed_winner": peak_winner,
            "peak_speed_top_models": peak_top_models,
            "showcase": showcase,
            "by_model": route_breakdown,
        })

    rounded_by_model = {
        m: {
            k: (round(v, 4) if isinstance(v, float) else v)
            for k, v in stats.items()
        }
        for m, stats in totals.items()
    }
    standings = sorted(
        models,
        key=lambda m: (
            -rounded_by_model[m]["total_points"],
            -rounded_by_model[m]["completed_count"],
            rounded_by_model[m]["fall_count"],
            m,
        ),
    )
    return {
        "num_routes": num_routes,
        "standings": standings,
        "by_model": rounded_by_model,
        "per_route": per_route_results,
        "round_showcase": [r["showcase"] for r in per_route_results],
    }
