import unittest

from tools.parkour import Keys, Parkour, guide, rooftops
from tools.pilot_sim import Action, Course, DT, TAKEOFF
from tools.urban_arena import Arena, LEGACY, PUBLIC, Trial


FAR_TARGETS = (
    ("a", (900.0, 0.0, 0.0)),
    ("b", (900.0, 300.0, 0.0)),
    ("c", (900.0, -300.0, 0.0)),
    ("d", (900.0, 0.0, 200.0)),
)
FLAT_TRIAL = Trial(
    Course((0.0, 0.0, 0.0), 1200.0, -1000.0,
           (((-1000.0, -500.0, -40.0), (1000.0, 500.0, 0.0)),)),
    FAR_TARGETS,
)
PLATFORM_TRIAL = Trial(
    Course((0.0, 0.0, 0.0), 1200.0, -1000.0,
           (((-200.0, -100.0, -40.0), (100.0, 100.0, 0.0)),)),
    FAR_TARGETS,
)


def walk_off(test, physics):
    env = Arena(PLATFORM_TRIAL, physics=physics)
    test.assertTrue(env.state.grounded)
    for _ in range(100):
        before = env.state
        state = env.step(Action(1))
        if not state.grounded:
            test.assertTrue(before.grounded)
            return env, state
    test.fail("did not leave platform")


class ParkourBoundaryTests(unittest.TestCase):
    def test_public_flat_same_height_jump_analytic_750(self):
        self.assertEqual(
            (PUBLIC.gravity, PUBLIC.air_accel, PUBLIC.grace_ticks),
            (750.0, 500.0, 12),
        )
        env = Arena(FLAT_TRIAL, physics=PUBLIC)
        state = env.step(Action(jump=True))
        self.assertEqual(state.events, ("jump",))
        self.assertFalse(state.grounded)
        self.assertAlmostEqual(
            state.pos[2], TAKEOFF * DT - PUBLIC.gravity * DT * DT / 2, places=9)
        self.assertAlmostEqual(
            state.vel[2], TAKEOFF - PUBLIC.gravity * DT, places=9)
        peak = state.pos[2]
        for tick in range(2, 55):
            state = env.step(Action())
            t = tick * DT
            self.assertEqual(state.events, ())
            self.assertFalse(state.grounded)
            self.assertAlmostEqual(
                state.pos[2],
                TAKEOFF * t - PUBLIC.gravity * t * t / 2,
                places=7,
            )
            self.assertAlmostEqual(
                state.vel[2], TAKEOFF - PUBLIC.gravity * t, places=7)
            peak = max(peak, state.pos[2])
        self.assertEqual(state.tick, 54)
        self.assertAlmostEqual(peak, 77.0625, places=7)
        landed = env.step(Action())
        self.assertEqual(landed.tick, 55)
        self.assertEqual(landed.events, ("land",))
        self.assertTrue(landed.grounded)
        self.assertEqual((landed.pos[2], landed.vel[2]), (0.0, 0.0))
        self.assertTrue(landed.air_jump)
        self.assertEqual(landed.grace, 0)

        legacy = Arena(FLAT_TRIAL)
        self.assertEqual(legacy.physics, LEGACY)
        legacy.step(Action(jump=True))
        for _ in range(49):
            state = legacy.step(Action())
            self.assertFalse(state.grounded)
        state = legacy.step(Action())
        self.assertEqual((state.tick, state.grounded, state.events),
                         (51, True, ("land",)))
        self.assertEqual((state.pos[2], state.vel[2]), (0.0, 0.0))

    def test_grace_12_end_and_expiry(self):
        env, state = walk_off(self, PUBLIC)
        self.assertEqual(state.grace, 12)
        self.assertEqual(state.events, ())
        self.assertTrue(state.air_jump)
        self.assertGreater(state.pos[0], 112.0)

        for delay in (0, 11, 12):
            env, state = walk_off(self, PUBLIC)
            for index in range(delay):
                state = env.step(Action())
                self.assertFalse(state.grounded)
                self.assertTrue(state.air_jump)
                self.assertEqual(state.grace, 12 - index - 1)
            self.assertEqual(state.grace, max(0, 12 - delay))
            jumped = env.step(Action(jump=True))
            self.assertEqual(jumped.grace, 0)
            self.assertAlmostEqual(
                jumped.vel[2], TAKEOFF - PUBLIC.gravity * DT, places=9)
            if delay < 12:
                self.assertEqual(jumped.events, ("jump",))
                self.assertTrue(jumped.air_jump)
            else:
                self.assertEqual(jumped.events, ("air_jump",))
                self.assertFalse(jumped.air_jump)

        env, state = walk_off(self, LEGACY)
        self.assertEqual(state.grace, 0)
        self.assertEqual(env.step(Action(jump=True)).events, ("air_jump",))
        ground_jump = Arena(FLAT_TRIAL, physics=PUBLIC).step(Action(jump=True))
        self.assertEqual(ground_jump.grace, 0)
        self.assertFalse(ground_jump.grounded)

    def test_interleaved_configs_keep_independent_state(self):
        pair = [Arena(FLAT_TRIAL, physics=PUBLIC),
                Arena(FLAT_TRIAL, physics=LEGACY)]
        refs = [Arena(FLAT_TRIAL, physics=PUBLIC),
                Arena(FLAT_TRIAL, physics=LEGACY)]
        self.assertIs(pair[0].physics, PUBLIC)
        self.assertIs(pair[1].physics, LEGACY)
        landed = [None, None]
        for tick in range(1, 61):
            action = Action(jump=(tick == 1), right=1)
            for index in (0, 1):
                state = pair[index].step(action)
                self.assertEqual(state, refs[index].step(action))
                if state.events and state.events[-1] == "land":
                    landed[index] = tick
            if tick == 5:
                self.assertGreater(pair[0].state.vel[1], pair[1].state.vel[1])
        self.assertEqual(landed, [55, 51])
        self.assertTrue(pair[0].state.grounded)
        self.assertTrue(pair[1].state.grounded)
        saved = pair[1].state
        pair[0].reset()
        self.assertEqual(pair[1].state, saved)
        self.assertEqual(pair[0].state.tick, 0)

        a = Parkour(side=1, physics=PUBLIC)
        b = Parkour(side=-1, physics=LEGACY)
        ra = Parkour(side=1, physics=PUBLIC)
        rb = Parkour(side=-1, physics=LEGACY)
        self.assertEqual((a.reset(30), b.reset(-30)),
                         (ra.reset(30), rb.reset(-30)))
        for index in range(12):
            key_a = Keys(w=True, jump=index == 0, yaw=0.25)
            key_b = Keys(d=True, duck=True, pitch=-0.5)
            self.assertEqual(a.step(key_a, 2), ra.step(key_a, 2))
            self.assertEqual(b.step(key_b, 2), rb.step(key_b, 2))

    def test_mirrored_geometry_and_turning(self):
        left, right = rooftops(-1), rooftops(1)
        for a, b in zip(left.course.boxes, right.course.boxes):
            self.assertEqual((a[0][0], a[1][0], a[0][2], a[1][2]),
                             (b[0][0], b[1][0], b[0][2], b[1][2]))
            self.assertEqual((a[0][1], a[1][1]), (-b[1][1], -b[0][1]))
        self.assertEqual(len(left.course.boxes), len(right.course.boxes))
        for (name_a, point_a), (name_b, point_b) in zip(
                left.targets, right.targets):
            self.assertEqual(name_a, name_b)
            self.assertEqual((point_a[0], point_a[2]),
                             (point_b[0], point_b[2]))
            self.assertEqual(point_a[1], -point_b[1])
        self.assertEqual(left.landings, right.landings)

        finals = []
        turns = []
        for side in (-1, 1):
            sim = Parkour(side)
            obs = sim.reset(0)
            events = []
            rewards = 0.0
            first_turn = 0
            while True:
                keys = guide(obs)
                if first_turn == 0 and keys.yaw:
                    first_turn = keys.yaw
                obs, reward, done, info = sim.step(keys)
                rewards += reward
                events.extend(info["events"])
                if done:
                    break
            state = sim.env.state
            finals.append((state, len(state.entries), events, rewards, sim.yaw))
            turns.append(first_turn)
        self.assertNotEqual(turns[0], 0)
        self.assertEqual(turns[0], -turns[1])
        a, b = finals[0][0], finals[1][0]
        self.assertAlmostEqual(a.pos[0], b.pos[0], places=4)
        self.assertAlmostEqual(a.pos[1], -b.pos[1], places=4)
        self.assertAlmostEqual(a.pos[2], b.pos[2], places=4)
        self.assertEqual((a.tick, finals[0][1], finals[0][2]),
                         (b.tick, finals[1][1], finals[1][2]))
        self.assertEqual(finals[0][2], ["jump", "land"] * 3)
        self.assertAlmostEqual(finals[0][3], finals[1][3], places=9)
        self.assertAlmostEqual(finals[0][4], -finals[1][4], places=4)

    def test_full_angle_sweep_both_sides(self):
        results = {}
        failures = []
        for side in (-1, 1):
            for yaw in range(-90, 91, 15):
                sim = Parkour(side)
                obs = sim.reset(yaw)
                events = []
                rewards = 0.0
                while True:
                    obs, reward, done, info = sim.step(guide(obs))
                    rewards += reward
                    events.extend(info["events"])
                    if done:
                        break
                state = sim.env.state
                record = dict(end=state.end, gates=len(state.entries),
                              ticks=state.tick, pos=state.pos,
                              jumps=events.count("jump"),
                              lands=events.count("land"), reward=rewards)
                results[(side, yaw)] = record
                if (record["end"], record["gates"], record["jumps"],
                        record["lands"]) != ("finish", 5, 3, 3):
                    failures.append((side, yaw, record))
        self.assertEqual(failures, [], msg=f"first failure: {failures[:1]}")
        first_diff = None
        for yaw in range(-90, 91, 15):
            left = results[(-1, yaw)]
            right = results[(1, -yaw)]
            if (left["end"], left["gates"], left["ticks"],
                    left["jumps"], left["lands"]) != (
                        right["end"], right["gates"], right["ticks"],
                        right["jumps"], right["lands"]):
                first_diff = ("summary", yaw, -yaw, left, right)
                break
            if (abs(left["pos"][0] - right["pos"][0]) > 1e-6
                    or abs(left["pos"][1] + right["pos"][1]) > 1e-6
                    or abs(left["pos"][2] - right["pos"][2]) > 1e-6
                    or abs(left["reward"] - right["reward"]) > 1e-9):
                first_diff = ("state", yaw, -yaw, left, right)
                break
        self.assertIsNone(first_diff, msg=f"first mirror difference: {first_diff}")
        self.assertEqual(len(results), 26)
        for yaw in range(-90, 91, 15):
            left = results[(-1, yaw)]
            right = results[(1, yaw)]
            self.assertEqual(
                (left["end"], left["gates"], left["ticks"],
                 left["jumps"], left["lands"], round(left["reward"], 9)),
                (right["end"], right["gates"], right["ticks"],
                 right["jumps"], right["lands"], round(right["reward"], 9)),
            )

    def test_multistep_events_are_complete(self):
        keys = Keys(w=True, jump=True)
        sim = Parkour(side=-1)
        sim.reset(0)
        _, reward, done, info = sim.step(keys, 60)
        self.assertFalse(done)
        self.assertEqual(info["ticks"], 60)
        self.assertEqual(info["events"], ("jump", "land"))
        self.assertEqual(sim.env.state.tick, 60)

        ref = Parkour(side=-1)
        ref.reset(0)
        events = []
        total = 0.0
        for _ in range(60):
            _, part, done, detail = ref.step(keys, 1)
            total += part
            events.extend(detail["events"])
        self.assertFalse(done)
        self.assertEqual(tuple(events), info["events"])
        self.assertEqual(ref.env.state, sim.env.state)
        self.assertAlmostEqual(total, reward, places=12)

        for side in (-1, 1):
            multi = Parkour(side)
            obs = multi.reset(0)
            chunks = []
            events_multi = []
            reward_multi = 0.0
            while True:
                action = guide(obs)
                obs, reward, done, info = multi.step(action, 3)
                chunks.append((action, info["ticks"]))
                events_multi.extend(info["events"])
                reward_multi += reward
                if done:
                    break
            self.assertEqual(multi.env.state.end, "finish")
            self.assertEqual(events_multi, ["jump", "land"] * 3)

            single = Parkour(side)
            single.reset(0)
            events_single = []
            reward_single = 0.0
            done = False
            for action, count in chunks:
                for _ in range(count):
                    _, reward, done, info = single.step(action, 1)
                    reward_single += reward
                    events_single.extend(info["events"])
                    if done:
                        break
                if done:
                    break
            self.assertTrue(done)
            self.assertEqual(events_single, events_multi)
            self.assertEqual(single.env.state, multi.env.state)
            self.assertEqual(len(multi.env.state.entries), 5)
            self.assertAlmostEqual(reward_single, reward_multi, places=9)


if __name__ == "__main__":
    unittest.main()
