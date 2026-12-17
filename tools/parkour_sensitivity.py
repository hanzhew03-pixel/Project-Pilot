"""Independent offline recheck for parkour: canopy observations and sensitivity.

Only standard library, fixed guide and geometry. Every sensitivity run creates
its own Physics instance. This is an analysis of the simulator, not real-game
calibration; no physics, controller or threshold is tuned here.
"""
import argparse
from math import dist
import json

from tools.parkour import Parkour, guide
from tools.urban_arena import Physics, PUBLIC

GRAVITIES = (735.0, 750.0, 765.0)
AIR_ACCELS = (475.0, 500.0, 525.0)
GRACE_TICKS = 12
SIDES = (-1, 1)
YAWS = (-45, 0, 45)
FREQUENCIES = (10, 20)
SWEEP_YAWS = tuple(range(-90, 91, 15))


def _landing(state):
    return {
        "tick": state.tick,
        "pos": tuple(state.pos),
        "speed": state.speed,
    }


def run_case(physics, side, yaw, hz, *, trial=None):
    """Run fixed guide at hz (decision every 60/hz physics ticks)."""
    if not isinstance(physics, Physics):
        raise TypeError("physics must be Physics")
    sim = Parkour(side, physics=physics, trial=trial)
    if sim.env.physics is not physics:
        raise AssertionError("Physics instance was not used by this env")
    obs = sim.reset(yaw)
    decision_ticks = 60 // hz
    landings = []
    events = []
    reward_total = 0.0
    while True:
        keys = guide(obs)
        for _ in range(decision_ticks):
            obs, reward, done, info = sim.step(keys, 1)
            reward_total += reward
            events.extend(info["events"])
            if "land" in info["events"]:
                landings.append(_landing(sim.env.state))
            if done:
                break
        if done:
            break
    state = sim.env.state
    return {
        "side": side,
        "yaw": yaw,
        "hz": hz,
        "end": state.end,
        "gates": len(state.entries),
        "ticks": state.tick,
        "time_s": state.tick / 60,
        "landings": landings,
        "events": tuple(events),
        "reward": reward_total,
        "final_pos": tuple(state.pos),
        "final_speed": state.speed,
    }


def align_landings(base, perturbed):
    """Order-preserving alignment. Unmatched landings are reported explicitly.

    When counts differ, the shorter sequence is matched monotonically into the
    longer sequence with minimum total Euclidean position distance. Matching
    chooses edit positions without a distance cutoff; unmatched landings are
    those skipped by the longer sequence.
    """
    if len(base) == len(perturbed):
        pairs = [{
            "baseline_index": i,
            "perturbed_index": i,
            "same_ordinal": True,
            "baseline": base[i],
            "perturbed": perturbed[i],
        } for i in range(len(base))]
        return pairs, [], False

    short_is_base = len(base) < len(perturbed)
    short = base if short_is_base else perturbed
    long = perturbed if short_is_base else base
    s_len, l_len = len(short), len(long)
    inf = float("inf")
    dp = [[inf] * (l_len + 1) for _ in range(s_len + 1)]
    back = [[None] * (l_len + 1) for _ in range(s_len + 1)]
    for j in range(l_len + 1):
        dp[0][j] = 0.0
    for i in range(1, s_len + 1):
        for j in range(1, l_len + 1):
            best = dp[i][j - 1]
            move = ("skip", i, j - 1)
            if dp[i - 1][j - 1] < inf:
                cost = dp[i - 1][j - 1] + dist(
                    short[i - 1]["pos"], long[j - 1]["pos"])
                if cost <= best:
                    best = cost
                    move = ("match", i - 1, j - 1)
            dp[i][j] = best
            back[i][j] = move
    matched = []
    unmatched_long_indices = []
    i, j = s_len, l_len
    while i > 0:
        move, ni, nj = back[i][j]
        if move == "match":
            matched.append((ni, nj))
            i, j = ni, nj
        else:
            unmatched_long_indices.append(nj)
            j = nj
    unmatched_long_indices.extend(range(j))
    matched.sort()
    pairs = []
    for short_index, long_index in matched:
        if short_is_base:
            base_index, perturbed_index = short_index, long_index
        else:
            base_index, perturbed_index = long_index, short_index
        pairs.append({
            "baseline_index": base_index,
            "perturbed_index": perturbed_index,
            "same_ordinal": base_index == perturbed_index,
            "baseline": base[base_index],
            "perturbed": perturbed[perturbed_index],
        })
    unmatched = []
    for long_index in sorted(unmatched_long_indices):
        side = "perturbed" if short_is_base else "baseline"
        unmatched.append({
            "side": side,
            "index": long_index,
            "landing": long[long_index],
        })
    order_changed = any(
        not pair["same_ordinal"] for pair in pairs)
    return pairs, unmatched, order_changed


def compare_landings(base, perturbed):
    pairs, unmatched, order_changed = align_landings(base, perturbed)
    for pair in pairs:
        pair["position_diff"] = dist(
            pair["baseline"]["pos"], pair["perturbed"]["pos"])
        pair["speed_diff"] = (
            pair["perturbed"]["speed"] - pair["baseline"]["speed"])
        pair["abs_speed_diff"] = abs(pair["speed_diff"])
    if not unmatched and not order_changed:
        category = "pairable"
    elif order_changed:
        category = "order_changed"
    else:
        category = "unmatched_only"
    return {
        "category": category,
        "pairs": pairs,
        "unmatched": unmatched,
        "order_changed": order_changed,
    }


def canopy_check():
    sim = Parkour(side=1)
    obs = sim.reset(0)
    summary = {
        "regions": {"inside": 0, "overhang": 0, "clear": 0},
        "inside_high_zero": 0,
        "blocked_can_stand_false": 0,
        "blocked_guide_duck": 0,
        "overhang_examples": [],
        "clear_can_stand_true": 0,
        "clear_guide_duck_false": 0,
        "ok": True,
    }
    while not sim.env.state.end:
        x = sim.env.state.pos[0]
        if 698 < x < 812:
            summary["blocked_can_stand_false"] += int(not obs["can_stand"])
            summary["blocked_guide_duck"] += int(bool(guide(obs).duck))
            if obs["can_stand"] or not guide(obs).duck:
                summary["ok"] = False
            if 710 < x < 800:
                summary["regions"]["inside"] += 1
                summary["inside_high_zero"] += int(obs["high"] == 0)
                if obs["high"] != 0:
                    summary["ok"] = False
            elif x > 800:
                summary["regions"]["overhang"] += 1
                if len(summary["overhang_examples"]) < 3:
                    summary["overhang_examples"].append({
                        "x": x, "high": obs["high"], "low": obs["low"],
                        "can_stand": obs["can_stand"],
                        "duck": guide(obs).duck,
                        "crouched": sim.env.state.crouched,
                    })
        elif 813 < x < 850:
            summary["regions"]["clear"] += 1
            summary["clear_can_stand_true"] += int(bool(obs["can_stand"]))
            summary["clear_guide_duck_false"] += int(not guide(obs).duck)
            if not obs["can_stand"] or guide(obs).duck:
                summary["ok"] = False
        obs, _, done, _ = sim.step(guide(obs))
        if done:
            break
    if summary["inside_high_zero"] != summary["regions"]["inside"]:
        summary["ok"] = False
    return summary


def baseline_sweep():
    result = {}
    for hz in FREQUENCIES:
        runs = []
        for side in SIDES:
            for yaw in SWEEP_YAWS:
                physics = Physics(PUBLIC.gravity, PUBLIC.air_accel,
                                  PUBLIC.grace_ticks)
                run = run_case(physics, side, yaw, hz)
                runs.append(run)
        ticks = [run["ticks"] for run in runs]
        failures = [
            {"side": run["side"], "yaw": run["yaw"],
             "end": run["end"], "gates": run["gates"],
             "pos": run["final_pos"]}
            for run in runs
            if run["end"] != "finish" or run["gates"] != 5
        ]
        result[str(hz)] = {
            "runs": len(runs),
            "finished_num": sum(run["end"] == "finish" for run in runs),
            "finished_den": len(runs),
            "gates_num": sum(run["gates"] for run in runs),
            "gates_den": 5 * len(runs),
            "ticks_min": min(ticks),
            "ticks_max": max(ticks),
            "time_s_min": min(ticks) / 60,
            "time_s_max": max(ticks) / 60,
            "all_finished_5gates": not failures,
            "failures": failures,
        }
    return result


def _case_result(result, key):
    return {
        "gravity": key[0],
        "air_accel": key[1],
        "hz": key[2],
        "side": key[3],
        "yaw": key[4],
        "end": result["end"],
        "gates": result["gates"],
        "ticks": result["ticks"],
        "time_s": result["time_s"],
        "landings": result["landings"],
        "final_pos": result["final_pos"],
        "final_speed": result["final_speed"],
    }


def sensitivity():
    runs = {}
    physics_instances = []
    for gravity in GRAVITIES:
        for air_accel in AIR_ACCELS:
            for hz in FREQUENCIES:
                for side in SIDES:
                    for yaw in YAWS:
                        physics = Physics(gravity, air_accel, GRACE_TICKS)
                        physics_instances.append(physics)
                        key = (gravity, air_accel, hz, side, yaw)
                        runs[key] = run_case(physics, side, yaw, hz)
    if len(physics_instances) != 108:
        raise AssertionError("expected one independent Physics per run")
    if len({id(p) for p in physics_instances}) != 108:
        raise AssertionError("Physics instances were shared")

    groups = []
    unmatched_all = []
    order_changed_cases = []
    first_failure = None
    max_position = None
    max_speed = None
    maxima = {
        "pairable": {"position": None, "speed": None},
        "order_changed": {"position": None, "speed": None},
    }
    total_category = {"pairable": 0, "order_changed": 0, "unmatched_only": 0}
    total_unmatched = 0
    total_pairs = {"pairable": 0, "order_changed": 0}
    total_pairable_stats = {"position": [], "abs_speed": []}
    total_ordered_stats = {"position": [], "abs_speed": []}

    for gravity in GRAVITIES:
        for air_accel in AIR_ACCELS:
            for hz in FREQUENCIES:
                group_runs = []
                group_pairs = {"pairable": [], "order_changed": []}
                group_unmatched = []
                group_order_changed_runs = 0
                group_pairable_runs = 0
                for side in SIDES:
                    for yaw in YAWS:
                        key = (gravity, air_accel, hz, side, yaw)
                        run = runs[key]
                        group_runs.append(run)
                        if first_failure is None and (
                                run["end"] != "finish" or run["gates"] != 5):
                            first_failure = _case_result(run, key)
                        base_key = (750.0, 500.0, hz, side, yaw)
                        comparison = compare_landings(
                            runs[base_key]["landings"], run["landings"])
                        total_category[comparison["category"]] += 1
                        if comparison["category"] == "pairable":
                            group_pairable_runs += 1
                        elif comparison["category"] == "order_changed":
                            group_order_changed_runs += 1
                        for pair in comparison["pairs"]:
                            bucket = ("pairable"
                                      if comparison["category"] == "pairable"
                                      else "order_changed")
                            group_pairs[bucket].append(pair)
                            total_pairs[bucket] += 1
                            stats = (total_pairable_stats
                                     if bucket == "pairable"
                                     else total_ordered_stats)
                            stats["position"].append(pair["position_diff"])
                            stats["abs_speed"].append(pair["abs_speed_diff"])
                            record = {
                                "value": pair["position_diff"],
                                "key": key,
                                "baseline_key": base_key,
                                "baseline_index": pair["baseline_index"],
                                "perturbed_index": pair["perturbed_index"],
                                "baseline": pair["baseline"],
                                "perturbed": pair["perturbed"],
                                "category": comparison["category"],
                            }
                            speed_record = dict(record)
                            speed_record["value"] = pair["abs_speed_diff"]
                            speed_record["signed"] = pair["speed_diff"]
                            if max_position is None or (
                                    pair["position_diff"]
                                    > max_position["value"]):
                                max_position = record
                            if max_speed is None or (
                                    pair["abs_speed_diff"]
                                    > max_speed["value"]):
                                max_speed = speed_record
                            bucket_max = maxima[bucket]
                            if (bucket_max["position"] is None or
                                    pair["position_diff"]
                                    > bucket_max["position"]["value"]):
                                bucket_max["position"] = record
                            if (bucket_max["speed"] is None or
                                    pair["abs_speed_diff"]
                                    > bucket_max["speed"]["value"]):
                                bucket_max["speed"] = speed_record
                        for item in comparison["unmatched"]:
                            entry = {
                                "key": key,
                                "baseline_key": base_key,
                                "side": item["side"],
                                "index": item["index"],
                                "landing": item["landing"],
                            }
                            group_unmatched.append(entry)
                            unmatched_all.append(entry)
                            total_unmatched += 1
                        if comparison["order_changed"]:
                            order_changed_cases.append({
                                "key": key,
                                "baseline_key": base_key,
                                "category": comparison["category"],
                                "base_landings": len(runs[base_key]["landings"]),
                                "perturbed_landings": len(run["landings"]),
                                "unmatched": comparison["unmatched"],
                                "pairs": [
                                    {"baseline_index": p["baseline_index"],
                                     "perturbed_index": p["perturbed_index"],
                                     "position_diff": p["position_diff"],
                                     "speed_diff": p["speed_diff"]}
                                    for p in comparison["pairs"]
                                ],
                            })
                ticks = [run["ticks"] for run in group_runs]
                counts = {}
                for run in group_runs:
                    k = str(len(run["landings"]))
                    counts[k] = counts.get(k, 0) + 1

                def stats(plist):
                    if not plist:
                        return {"pairs": 0, "max_position_diff": None,
                                "mean_position_diff": None,
                                "max_abs_speed_diff": None,
                                "mean_abs_speed_diff": None}
                    return {
                        "pairs": len(plist),
                        "max_position_diff": max(p["position_diff"] for p in plist),
                        "mean_position_diff": sum(p["position_diff"] for p in plist) / len(plist),
                        "max_abs_speed_diff": max(p["abs_speed_diff"] for p in plist),
                        "mean_abs_speed_diff": sum(p["abs_speed_diff"] for p in plist) / len(plist),
                    }
                groups.append({
                    "gravity": gravity,
                    "air_accel": air_accel,
                    "hz": hz,
                    "runs": len(group_runs),
                    "finished_num": sum(run["end"] == "finish" for run in group_runs),
                    "finished_den": len(group_runs),
                    "gates_num": sum(run["gates"] for run in group_runs),
                    "gates_den": 5 * len(group_runs),
                    "ticks_mean": sum(ticks) / len(ticks),
                    "ticks_min": min(ticks),
                    "ticks_max": max(ticks),
                    "time_s_mean": sum(ticks) / len(ticks) / 60,
                    "time_s_min": min(ticks) / 60,
                    "time_s_max": max(ticks) / 60,
                    "landing_count_distribution": counts,
                    "pairable_runs": group_pairable_runs,
                    "order_changed_runs": group_order_changed_runs,
                    "unmatched_landings": len(group_unmatched),
                    "pairable_pairs": stats(group_pairs["pairable"]),
                    "order_changed_pairs": stats(group_pairs["order_changed"]),
                })

    def block(stats):
        return {
            "std": {
                "pairs": len(stats["position"]),
                "max_position_diff": max(stats["position"]) if stats["position"] else None,
                "mean_position_diff": (sum(stats["position"]) / len(stats["position"])
                                       if stats["position"] else None),
                "max_abs_speed_diff": max(stats["abs_speed"]) if stats["abs_speed"] else None,
                "mean_abs_speed_diff": (sum(stats["abs_speed"]) / len(stats["abs_speed"])
                                        if stats["abs_speed"] else None),
            }
        }
    return {
        "meta": {
            "gravities": GRAVITIES,
            "air_accels": AIR_ACCELS,
            "grace_ticks": GRACE_TICKS,
            "sides": SIDES,
            "yaws": YAWS,
            "frequencies": FREQUENCIES,
            "runs": 108,
            "physics_instances": len(physics_instances),
        },
        "runs_summary": {
            "finished_num": sum(run["end"] == "finish" for run in runs.values()),
            "finished_den": len(runs),
            "gates_num": sum(run["gates"] for run in runs.values()),
            "gates_den": 5 * len(runs),
            "ticks_min": min(run["ticks"] for run in runs.values()),
            "ticks_max": max(run["ticks"] for run in runs.values()),
            "landing_counts": {
                str(count): sum(len(run["landings"]) == count
                                for run in runs.values())
                for count in sorted({len(run["landings"]) for run in runs.values()})
            },
        },
        "categories": {
            "runs": total_category,
            "pairs": total_pairs,
            "unmatched_landings": total_unmatched,
            "pairable_stats": block(total_pairable_stats)["std"],
            "order_changed_stats": block(total_ordered_stats)["std"],
        },
        "groups": groups,
        "first_failure": first_failure,
        "max_position_deviation": max_position,
        "max_speed_deviation": max_speed,
        "maxima_by_category": maxima,
        "unmatched": unmatched_all,
        "order_changed_cases": order_changed_cases,
    }


def case_repro(gravity, air_accel, hz, side, yaw):
    base_physics = Physics(750.0, 500.0, GRACE_TICKS)
    target_physics = Physics(gravity, air_accel, GRACE_TICKS)
    base = run_case(base_physics, side, yaw, hz)
    target = run_case(target_physics, side, yaw, hz)
    comparison = compare_landings(base["landings"], target["landings"])
    return {
        "case": {"gravity": gravity, "air_accel": air_accel,
                 "hz": hz, "side": side, "yaw": yaw},
        "baseline": base,
        "perturbed": target,
        "comparison": comparison,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", nargs=5, metavar=("G", "A", "HZ", "SIDE", "YAW"))
    args = parser.parse_args()
    if args.case:
        g, a, hz, side, yaw = args.case
        payload = case_repro(float(g), float(a), int(hz), int(side), float(yaw))
    else:
        payload = {
            "canopy": canopy_check(),
            "baseline_sweep": baseline_sweep(),
            "sensitivity": sensitivity(),
        }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
