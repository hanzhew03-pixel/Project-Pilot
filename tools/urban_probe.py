"""合成脚本对照。可读环境真值，仅用于回归检查。"""
from collections import Counter
from dataclasses import asdict
import json
from math import atan2, degrees

from tools.pilot_sim import Action, HZ, RUN_SPEED
from tools.urban_arena import Arena, BOULEVARD, ROOFS, UNDERPASS, WALL, circuits


def control(profile, env):
    s = env.state
    x, y, _ = s.pos
    if profile == "underpass":
        return Action(1, crouch=265 < x < 485, jump=728 < x < 740)
    if profile == "roofs":
        leap = s.grounded and any(edge - 24 < x < edge for edge in (370, 830, 1400))
        boost = not s.grounded and s.air_jump and s.vel[2] < 20
        return Action(1, jump=leap or boost)
    if profile == "wall":
        return Action(1, jump=179 < x < 190 or 450 < x < 465)
    if profile == "hops" and s.tick >= 32:
        if s.tick == 32:
            return Action(1, jump=True)
        if s.tick < 69:
            side = -1 if 42 <= s.tick < 60 else 1
            return Action(right=side, yaw_deg=-6 * side)
        return Action(crouch=True, jump=s.grounded)
    if profile == "circuit":
        u, v, _ = env.target
        return Action(1, yaw_deg=degrees(atan2(v - y, u - x)))
    if profile == "straight" or profile == "hops":
        return Action(1)
    raise ValueError(profile)


def run(profile, trial):
    env = Arena(trial)
    counts = Counter()
    peak = speed_sum = 0.
    high = streak = longest = 0
    while not env.state.end:
        s = env.step(control(profile, env))
        counts.update(s.events)
        peak = max(peak, s.speed)
        speed_sum += s.speed
        fast = s.speed > RUN_SPEED + 1e-6
        high += fast
        streak = streak + 1 if fast else 0
        longest = max(longest, streak)
    return dict(profile=profile, order=[k for k, _ in trial.targets],
                ticks=s.tick, peak=round(peak, 2), final_speed=round(s.speed, 2),
                mean_speed=round(speed_sum / s.tick, 2), fast_fraction=round(high / s.tick, 4),
                longest_fast_s=round(longest / HZ, 3), events=dict(counts), **asdict(env.result()))


def main():
    cases = [("straight", UNDERPASS), ("underpass", UNDERPASS), ("roofs", ROOFS),
             ("wall", WALL), ("hops", BOULEVARD)]
    for n in (4, 5):
        cases.extend(("circuit", trial) for trial in circuits(17, n))
    for profile, trial in cases:
        print(json.dumps(run(profile, trial)))


if __name__ == "__main__":
    main()
