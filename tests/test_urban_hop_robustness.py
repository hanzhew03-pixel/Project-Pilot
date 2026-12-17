from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
import unittest

from tools.pilot_sim import HZ
from tools.urban_arena import Arena, BOULEVARD, GATE
from tools.urban_probe import control, hop_timing

START_TICK = 78
TARGET_NAMES = [name for name, _ in BOULEVARD.targets]
TARGET_X = [pos[0] for _, pos in BOULEVARD.targets]
OFFSETS = [(dx, dvx) for dx in (-12, 0, 12) for dvx in (-5, 0, 5)]
FREQUENCIES = (60, 30, 20, 10)
# 修正触地舍入后。每组按 60、30、20、10 Hz 穷举 1、2、3、6 个相位。
EXPECTED_FINISH = {
    (-12, -5): (0, 0, 0, 6),
    (-12, 0): (1, 2, 3, 6),
    (-12, 5): (1, 2, 3, 0),
    (0, -5): (0, 2, 0, 4),
    (0, 0): (1, 2, 3, 0),
    (0, 5): (1, 1, 3, 0),
    (12, -5): (1, 2, 3, 4),
    (12, 0): (1, 2, 3, 0),
    (12, 5): (1, 0, 3, 0),
}
HIGH_FREQUENCY_FAIL_GROUPS = {(-12, -5), (0, -5)}


@lru_cache(maxsize=1)
def standard_hop_state():
    env = Arena(BOULEVARD)
    carry = None
    while env.state.tick < START_TICK and not env.state.end:
        carry = control("hops", env)
        env.step(carry)
    if env.state.tick != START_TICK:
        raise AssertionError("standard hops did not reach tick 78")
    return env.state, carry


def simulate(dx, dvx, hz, phase):
    base, carry = standard_hop_state()
    stride = HZ // hz
    env = Arena(BOULEVARD)
    env.state = replace(
        base,
        pos=(base.pos[0] + dx, base.pos[1], base.pos[2]),
        vel=(base.vel[0] + dvx, base.vel[1], base.vel[2]),
    )
    action = carry
    landings = []
    waits = []
    drops = []
    cycle_losses = []
    ordinary_jumps = 0
    last_land = None
    while not env.state.end:
        tick = env.state.tick
        if (tick - START_TICK) % stride == phase:
            action = control("hops", env)
        before = env.state
        state = env.step(action)
        if "land" in state.events:
            last_land = state.tick
            landings.append((state.tick, state.pos[0], state.speed))
        if "jump" in state.events and "slide_jump" not in state.events:
            ordinary_jumps += 1
        if "slide_jump" in state.events:
            cycle_losses.append(landings[-1][2] - state.speed)
            if len(drops) < 6:
                drops.append(before.speed - state.speed)
            waits.append(state.tick - 1 - last_land)
            last_land = None
    completed = len(state.entries)
    missed = None
    missed_closest = None
    if completed < len(TARGET_NAMES):
        missed = TARGET_NAMES[completed]
        center = TARGET_X[completed]
        missed_closest = min(
            (abs(x - center), x - center) for _, x, _ in landings
        )[1]
    last = landings[-1]
    nearest = min((abs(last[1] - center), last[1] - center, name)
                  for name, center in zip(TARGET_NAMES, TARGET_X))
    return dict(
        dx=dx, dvx=dvx, hz=hz, phase=phase, ticks=state.tick,
        end=state.end, completed=completed, total=len(TARGET_NAMES),
        first_missed=missed, missed_closest_dx=missed_closest,
        last_landing=last, last_landing_dx_nearest=nearest[1],
        last_landing_nearest=nearest[2],
        landings=tuple(landings), wait_ticks=tuple(waits),
        slide_jumps=len(waits), first_six_drops=tuple(drops),
        cycle_losses=tuple(cycle_losses), ordinary_jumps=ordinary_jumps,
        final_pos=state.pos, final_speed=state.speed,
    )


@lru_cache(maxsize=1)
def run_matrix():
    return tuple(
        simulate(dx, dvx, hz, phase)
        for dx, dvx in OFFSETS
        for hz in FREQUENCIES
        for phase in range(HZ // hz)
    )


class UrbanHopRobustnessTests(unittest.TestCase):
    def test_matrix_shape_and_zero_offset_matches_hop_timing(self):
        cases = run_matrix()
        self.assertEqual(len(cases), 108)
        self.assertEqual(
            len({(c["dx"], c["dvx"], c["hz"], c["phase"]) for c in cases}),
            108,
        )
        for c in cases:
            if (c["dx"], c["dvx"]) != (0, 0):
                continue
            ref = hop_timing(c["hz"], c["phase"])
            self.assertEqual(c["ticks"], ref["ticks"])
            self.assertEqual(c["end"], ref["end"])
            self.assertEqual(c["completed"], ref["completed"])
            self.assertEqual(c["wait_ticks"], tuple(ref["wait_ticks"]))
            self.assertEqual(
                [(t, round(x, 3), round(s, 3)) for t, x, s in c["landings"]],
                ref["landings"],
            )

    def test_group_finish_counts_and_high_frequency_failures(self):
        cases = run_matrix()
        by_group = defaultdict(list)
        for c in cases:
            by_group[(c["dx"], c["dvx"])].append(c)
        for group, counts in EXPECTED_FINISH.items():
            with self.subTest(group=group):
                rows = by_group[group]
                self.assertEqual(len(rows), 12)
                actual = tuple(
                    sum(r["end"] == "finish" for r in rows if r["hz"] == hz)
                    for hz in FREQUENCIES
                )
                self.assertEqual(actual, counts)

        high_fail = {
            group for group, rows in by_group.items()
            if not any(r["end"] == "finish" for r in rows if r["hz"] == 60)
        }
        self.assertEqual(high_fail, HIGH_FREQUENCY_FAIL_GROUPS)
        paired = [c for c in cases if (c["dx"], c["dvx"]) not in high_fail]
        self.assertEqual(len(paired), 84)
        for hz, expected in zip(FREQUENCIES, ((7, 7), (11, 14), (21, 21), (10, 42))):
            sample = [c for c in paired if c["hz"] == hz]
            self.assertEqual((sum(c["end"] == "finish" for c in sample), len(sample)), expected)

    def test_first_miss_and_completion_are_not_jump_counts(self):
        cases = run_matrix()
        self.assertEqual(Counter(c["end"] for c in cases),
                         {"finish": 61, "fall": 43, "timeout": 4})
        failed = [c for c in cases if c["end"] != "finish"]
        self.assertEqual(Counter(c["first_missed"] for c in failed),
                         {"830": 18, "1320": 15, "1800": 14})
        self.assertEqual(sum(c["missed_closest_dx"] < -GATE for c in failed), 10)
        self.assertEqual(sum(c["missed_closest_dx"] > GATE for c in failed), 37)
        for c in cases:
            self.assertEqual(c["end"] == "finish", c["completed"] == c["total"])
            self.assertAlmostEqual(c["last_landing_dx_nearest"],
                                   c["last_landing"][1] - float(c["last_landing_nearest"]))
        finished = [c for c in cases if c["end"] == "finish"]
        self.assertEqual(sum(c["slide_jumps"] >= 6 for c in finished), 59)
        self.assertEqual(sum(c["ordinary_jumps"] > 0 for c in finished), 2)
        self.assertTrue(all(c["hz"] == 10 for c in cases if c["ordinary_jumps"]))
        self.assertEqual(sum(c["ordinary_jumps"] > 0 for c in cases), 14)

    def test_flat_hop_prediction_and_drag(self):
        # 独立推算直线落点。等待 n 步的位移用等差数列，离地 51 步匀速。
        for c in run_matrix():
            stride = HZ // c["hz"]
            lands = c["landings"]
            self.assertEqual(lands[0][0], 83)
            self.assertEqual(c["first_six_drops"], (0.75,) * min(6, c["slide_jumps"]))
            for i, wait in enumerate(c["wait_ticks"]):
                tick, x, speed = lands[i]
                n = (START_TICK + c["phase"] - tick) % stride
                self.assertEqual(wait, n)
                self.assertAlmostEqual(c["cycle_losses"][i], .75 * (1 + n))
                if i + 1 < len(lands):
                    next_tick, next_x, next_speed = lands[i + 1]
                    self.assertEqual(next_tick, tick + n + 51)
                    self.assertAlmostEqual(next_speed, speed - .75 * (n + 1))
                    ground = n * speed - .75 * n * (n + 1) / 2
                    predicted_speed = speed - .75 * (n + 1)
                    self.assertAlmostEqual(next_x, x + (ground + 51 * predicted_speed) / HZ)


if __name__ == "__main__":
    unittest.main()
