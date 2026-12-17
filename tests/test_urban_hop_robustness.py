from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
import unittest

from tools.pilot_sim import Action, HZ
from tools.urban_arena import Arena, BOULEVARD, GATE
from tools.urban_probe import control, hop_timing

START_TICK = 78
TARGET_NAMES = [name for name, _ in BOULEVARD.targets]
TARGET_X = [pos[0] for _, pos in BOULEVARD.targets]
OFFSETS = [(dx, dvx) for dx in (-12, 0, 12) for dvx in (-5, 0, 5)]
FREQUENCIES = (60, 30, 20, 10)
EXPECTED_FINISH = {
    (-12, -5): (1, 2, 3, 6),
    (-12, 0): (1, 2, 0, 0),
    (-12, 5): (0, 0, 0, 0),
    (0, -5): (1, 2, 3, 5),
    (0, 0): (1, 2, 0, 0),
    (0, 5): (0, 0, 0, 0),
    (12, -5): (1, 2, 0, 0),
    (12, 0): (0, 0, 0, 0),
    (12, 5): (0, 0, 0, 0),
}
HIGH_FREQUENCY_FAIL_GROUPS = {(-12, 5), (0, 5), (12, 0), (12, 5)}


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
        if "slide_jump" in state.events:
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
        high_fail_cases = [
            c for c in cases if (c["dx"], c["dvx"]) in HIGH_FREQUENCY_FAIL_GROUPS
        ]
        self.assertEqual(len(high_fail_cases), 48)
        self.assertTrue(all(c["end"] == "fall" for c in high_fail_cases))

        pass_groups = set(OFFSETS) - HIGH_FREQUENCY_FAIL_GROUPS
        paired = [c for c in cases if (c["dx"], c["dvx"]) in pass_groups]
        self.assertEqual(len(paired), 60)
        self.assertEqual(sum(c["end"] == "finish" for c in paired), 32)
        for hz, expected in ((30, 10), (20, 6), (10, 11)):
            got = sum(c["end"] == "finish" for c in paired if c["hz"] == hz)
            self.assertEqual(got, expected)

    def test_first_missed_targets_and_terminal_fall_classification(self):
        cases = run_matrix()
        failed = [c for c in cases if c["end"] != "finish"]
        self.assertEqual(len(failed), 76)
        self.assertEqual(Counter(c["first_missed"] for c in failed),
                         Counter({"830": 47, "1320": 16, "1800": 13}))
        self.assertTrue(all(c["end"] == "fall" for c in failed))
        self.assertTrue(all(c["completed"] < c["total"] for c in failed))
        # Continues slide-jumping, but the closest landing to the first
        # missed target is beyond the 28-unit gate (all ahead of center).
        self.assertTrue(all(c["slide_jumps"] >= 6 for c in failed))
        deviations = [c["missed_closest_dx"] for c in failed]
        self.assertGreater(min(deviations), GATE)
        self.assertLess(max(deviations), 62.0)
        self.assertTrue(all(c["final_pos"][0] > 1800.0 for c in failed))
        # No missed jump press: every run has at least six slide jumps and
        # the first wait complies with its phase.
        self.assertTrue(all(c["slide_jumps"] >= 6 for c in cases))
        self.assertTrue(all(c["wait_ticks"][0] == c["phase"] for c in cases))

    def test_wait_ticks_and_first_six_jump_speed_drops(self):
        cases = run_matrix()
        for c in cases:
            waits = c["wait_ticks"]
            if c["hz"] == 60:
                expected_tail = (0,) * (len(waits) - 1)
            elif c["hz"] == 30:
                expected_tail = (0,) * (len(waits) - 1)
            else:
                expected_tail = (2,) * (len(waits) - 1)
            self.assertEqual(waits[0], c["phase"])
            self.assertEqual(waits[1:], expected_tail)
            self.assertEqual(c["first_six_drops"], (0.75,) * 6)
        # Last landing deviation relative to nearest route target is recorded
        # for every run (deterministic synthetic evidence only).
        for c in cases:
            self.assertTrue(any(
                abs(c["last_landing_dx_nearest"] - (c["last_landing"][1] - center))
                < 1e-9 for center in TARGET_X
            ))


if __name__ == "__main__":
    unittest.main()
