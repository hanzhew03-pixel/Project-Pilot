"""合成脚本对照。可读环境真值，仅用于回归检查。"""
import argparse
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


def hop_timing(hz, phase):
    """只改变接近首次落地后的决策节拍。时间均以 60 Hz 物理步计。"""
    if type(hz) is not int or hz not in (10, 20, 30, 60):
        raise ValueError("决策频率应为 10、20、30 或 60 Hz")
    stride = HZ // hz
    if type(phase) is not int or not 0 <= phase < stride:
        raise ValueError("相位超出一个决策周期")
    env = Arena(BOULEVARD)
    start = 78  # 固定助跑和空中转向，首次落地在第 83 步。
    landings, delays = [], []
    last_land = None
    while not env.state.end:
        tick = env.state.tick
        # 还没到第一轮决策时沿用第 77 步的输入，绝不预读落地。
        if tick < start or (tick - start) % stride == phase:
            action = control("hops", env)
        s = env.step(action)
        if "land" in s.events:
            last_land = s.tick
            landings.append((s.tick, round(s.pos[0], 3), round(s.speed, 3)))
        if "slide_jump" in s.events:
            # 下一物理步立刻按跳计为等待 0 步。
            delays.append(s.tick - 1 - last_land)
            last_land = None
    return dict(hz=hz, phase=phase, ticks=s.tick, end=s.end, completed=len(s.entries),
                landings=landings, wait_ticks=delays)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hop-timing", action="store_true")
    if parser.parse_args().hop_timing:
        for hz in (60, 30, 20, 10):
            for phase in range(HZ // hz):
                print(json.dumps(hop_timing(hz, phase)))
        return
    cases = [("straight", UNDERPASS), ("underpass", UNDERPASS), ("roofs", ROOFS),
             ("wall", WALL), ("hops", BOULEVARD)]
    for n in (4, 5):
        cases.extend(("circuit", trial) for trial in circuits(17, n))
    for profile, trial in cases:
        print(json.dumps(run(profile, trial)))


if __name__ == "__main__":
    main()
