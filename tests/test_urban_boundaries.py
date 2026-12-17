from dataclasses import replace
from random import Random
import unittest

from tools.pilot_sim import Action, DT, GRAVITY, TAKEOFF, _blocked
from tools.urban_arena import Arena, ArenaBatch, BOULEVARD, ROOFS, UNDERPASS, WALL
from tools.urban_probe import control, hop_timing

FACE = (1, -1, 108.0)


def wall_state(env, x=300.0, y=108.0, z=80.0, vx=320.0):
    return replace(
        env.state, pos=(x, y, z), vel=(vx, 0.0, 0.0), grounded=False,
        crouched=False, jump_held=False, sliding=False, air_jump=False,
        wall=FACE, used_wall=FACE, wall_ticks=5, tick=10,
    )


def airborne_landing_state(env, x=100.0):
    return replace(
        env.state, pos=(x, 380.0, 0.05), vel=(300.0, 0.0, 0.0),
        grounded=False, crouched=False, jump_held=False, sliding=False,
        air_jump=False, wall=None, used_wall=None, wall_ticks=0, tick=20,
    )


def grounded_slide_state(env, speed, sliding=True):
    return replace(
        env.state, pos=(100.0, 380.0, 0.0), vel=(speed, 0.0, 0.0),
        grounded=True, crouched=False, jump_held=False, sliding=sliding,
        air_jump=False, wall=None, used_wall=None, wall_ticks=0, tick=20,
    )


def frame_states(trial, segments):
    env = Arena(trial)
    states = [env.state]
    for action, ticks in segments:
        for _ in range(ticks):
            if env.state.end:
                break
            states.append(env.step(action))
    return env.state, states


def batch_replay(trial, segments, steps=None):
    batch = ArenaBatch([trial])
    for index, (action, ticks) in enumerate(segments):
        if batch.states[0].end:
            break
        count = ticks if steps is None or index != steps[0] else steps[1]
        batch.step([action], count)
    return batch.states[0]


def consistency_mismatch(seed, trial, segments):
    ref_end, ref_states = frame_states(trial, segments)
    bat_end = batch_replay(trial, segments)
    if bat_end == ref_end:
        return None
    tick = 0
    for idx, (action, ticks) in enumerate(segments):
        before = tick
        tick += ticks
        target = ref_states[min(tick, len(ref_states) - 1)]
        state = batch_replay(trial, segments[:idx + 1])
        if state != target:
            for j in range(1, ticks + 1):
                candidate = batch_replay(
                    trial, segments[:idx] + [(action, j)]
                )
                target_j = ref_states[min(before + j, len(ref_states) - 1)]
                if candidate != target_j:
                    repro = segments[:idx] + [(action, j)]
                    return dict(
                        seed=seed, trial=trial.targets[0][0],
                        first_divergent_tick=before + j,
                        action=action, repro_segments=repro,
                    )
            break
    return dict(seed=seed, trial=trial.targets[0][0],
                first_divergent_tick=None, action=None,
                repro_segments=segments)


class UrbanBoundaryTests(unittest.TestCase):
    def test_hop_decision_phase(self):
        ref = hop_timing(60, 0)
        self.assertEqual((ref["completed"], ref["end"]), (4, "finish"))
        self.assertEqual(ref["wait_ticks"], [0] * 6)
        for hz in (10, 20, 30, 60):
            for phase in range(60 // hz):
                record = hop_timing(hz, phase)
                self.assertEqual(record["landings"][0], ref["landings"][0])
                self.assertEqual(record["landings"][0][0], 83)
                self.assertEqual(record["wait_ticks"][0], (78 + phase - 83) % (60 // hz))
                for (tick, _, _), delay in zip(record["landings"], record["wait_ticks"]):
                    self.assertTrue(0 <= delay < 60 // hz)
                    self.assertEqual((tick + delay - 78) % (60 // hz), phase)
        for hz, phase in ((10, 6), (20, -1), (25, 0), (60, True)):
            with self.assertRaises(ValueError):
                hop_timing(hz, phase)

    def test_contact_starts_and_ends_within_one_tick(self):
        for x, jump, expected in (
            (751., False, ("wall_start", "wall_end")),
            (300., True, ("wall_start", "wall_jump", "wall_end")),
        ):
            with self.subTest(x=x, jump=jump):
                env = Arena(WALL)
                env.state = replace(wall_state(env, x=x), wall=None,
                                    used_wall=None, wall_ticks=0)
                s = env.step(Action(1, jump=jump))
                self.assertEqual(s.events, expected)
                self.assertIsNone(s.wall)
                self.assertEqual((s.wall_ticks, s.used_wall), (0, FACE))
                self.assertNotIn("wall_end", env.step(Action(1)).events)

    def test_wall_jump_uses_free_flight_from_takeoff(self):
        env = Arena(WALL)
        env.state = wall_state(env)
        z = env.state.pos[2]
        s = env.step(Action(1, jump=True))
        self.assertEqual(s.events, ("wall_jump", "wall_end"))
        self.assertAlmostEqual(s.vel[2], TAKEOFF - GRAVITY * DT)
        self.assertAlmostEqual(s.pos[2], z + TAKEOFF * DT - GRAVITY * DT**2 / 2)

    def test_wall_end_detach_keeps_last_wall_until_landing(self):
        env = Arena(WALL)
        env.state = wall_state(env, x=744.0)
        s = None
        wall_end_step = None
        for step in range(4):
            s = env.step(Action(1))
            if "wall_end" in s.events:
                wall_end_step = step
                break
        self.assertEqual(wall_end_step, 1)
        self.assertGreater(s.pos[0], 752.0)
        self.assertIsNone(s.wall)
        self.assertEqual(s.used_wall, FACE)
        self.assertEqual(s.wall_ticks, 0)
        self.assertFalse(s.grounded)
        self.assertEqual(s.events, ("wall_end",))

        # Returning into the same wall patch while airborne must not restart it.
        env.state = replace(
            s, pos=(710.0, 108.0, 80.0), vel=(320.0, 0.0, 0.0),
            grounded=False, wall=None, wall_ticks=0,
        )
        contact = env.state
        again = env.step(Action(1))
        self.assertIsNone(again.wall)
        self.assertNotIn("wall_start", again.events)
        env.state = replace(contact, used_wall=None)
        self.assertEqual(env.step(Action(1)).wall, FACE)
        self.assertEqual(again.used_wall, FACE)
        self.assertEqual(again.wall_ticks, 0)

    def test_moving_away_from_wall_ends_wallrun(self):
        env = Arena(WALL)
        env.state = wall_state(env, x=300.0)
        s = env.step(Action(right=-1))
        self.assertIn("wall_end", s.events)
        self.assertNotIn("wall_start", s.events)
        self.assertIsNone(s.wall)
        self.assertEqual(s.used_wall, FACE)
        self.assertEqual(s.wall_ticks, 0)
        self.assertLess(s.pos[1], 108.0)
        self.assertLess(s.vel[1], 0.0)

        # Turning back toward the wall does not reattach before landing.
        env.state = replace(s, pos=(300.0, 108.0, 80.0), vel=(320.0, 0.0, 0.0))
        toward = env.step(Action(1, right=1))
        self.assertIsNone(toward.wall)
        self.assertNotIn("wall_start", toward.events)
        self.assertEqual(toward.used_wall, FACE)

    def test_slide_jump_early_late_one_frame(self):
        # Landing frame: jumping one frame early while airborne with air_jump
        # already used latches jump_held and misses the first grounded press.
        env = Arena(BOULEVARD)
        env.state = airborne_landing_state(env)
        early = env.step(Action(crouch=True, jump=True))
        self.assertIn("land", early.events)
        self.assertIn("slide_start", early.events)
        self.assertNotIn("slide_jump", early.events)
        self.assertNotIn("air_jump", early.events)
        self.assertTrue(early.grounded and early.sliding and early.jump_held)
        held = env.step(Action(crouch=True, jump=True))
        self.assertNotIn("slide_jump", held.events)
        self.assertTrue(held.grounded and held.sliding)
        env.step(Action(crouch=True, jump=False))
        repress = env.step(Action(crouch=True, jump=True))
        self.assertIn("slide_jump", repress.events)

        # Late frame: land crouched first, then press jump on the next frame.
        env = Arena(BOULEVARD)
        env.state = airborne_landing_state(env)
        landed = env.step(Action(crouch=True, jump=False))
        self.assertIn("land", landed.events)
        self.assertIn("slide_start", landed.events)
        self.assertTrue(landed.grounded and landed.sliding)
        takeoff = env.step(Action(crouch=True, jump=True))
        self.assertEqual(takeoff.events, ("slide_jump", "jump"))
        self.assertFalse(takeoff.grounded)
        self.assertFalse(takeoff.sliding)
        self.assertAlmostEqual(takeoff.speed, 299.25)

        # Threshold edge: one frame late drops below SLIDE_OUT (165).
        env = Arena(BOULEVARD)
        env.state = grounded_slide_state(env, 165.5, True)
        delayed = env.step(Action(1, crouch=True, jump=False))
        self.assertFalse(delayed.sliding)
        self.assertNotIn("slide_jump", delayed.events)
        miss = env.step(Action(1, crouch=True, jump=True))
        self.assertNotIn("slide_jump", miss.events)
        self.assertIn("jump", miss.events)

        on_time_env = Arena(BOULEVARD)
        on_time_env.state = grounded_slide_state(on_time_env, 165.5, True)
        on_time = on_time_env.step(Action(1, crouch=True, jump=True))
        self.assertIn("slide_jump", on_time.events)
        self.assertIn("jump", on_time.events)

    def test_low_ceiling_blocks_standing_up_until_exit(self):
        env = Arena(UNDERPASS)
        env.state = replace(
            env.state, pos=(380.0, 0.0, 0.0), vel=(0.0, 0.0, 0.0),
            grounded=True, crouched=True, jump_held=False, sliding=False,
            tick=20,
        )
        self.assertTrue(_blocked(env.state.pos, env.hulls[0]))
        self.assertFalse(_blocked(env.state.pos, env.hulls[1]))
        stayed = env.step(Action())
        self.assertTrue(stayed.crouched)
        self.assertTrue(stayed.grounded)
        self.assertFalse(_blocked(stayed.pos, env.hulls[1]))

        # At the expanded ceiling edge, crouch is still forced for that frame,
        # then standing is allowed only after moving clear of the hull.
        env = Arena(UNDERPASS)
        env.state = replace(
            env.state, pos=(466.9, 0.0, 0.0), vel=(0.0, 0.0, 0.0),
            grounded=True, crouched=True, jump_held=False, sliding=False,
            tick=20,
        )
        edge = env.step(Action(forward=1))
        self.assertTrue(edge.crouched)
        self.assertTrue(_blocked((466.9, 0.0, 0.0), env.hulls[0]))
        self.assertGreater(edge.pos[0], 467.0)
        stood = env.step(Action())
        self.assertFalse(stood.crouched)
        self.assertFalse(_blocked(stood.pos, env.hulls[0]))

    def test_frame_by_frame_and_batched_actions_match_terminal_state(self):
        trials = (UNDERPASS, ROOFS, WALL, BOULEVARD)
        for seed in range(20):
            rng = Random(seed)
            for trial in trials:
                segments = []
                for _ in range(20):
                    action = Action(
                        rng.choice((-1, 0, 1)), rng.choice((-1, 0, 1)),
                        rng.randint(-180, 180), rng.random() < 0.2,
                        rng.random() < 0.3,
                    )
                    segments.append((action, rng.randint(1, 6)))
                mismatch = consistency_mismatch(seed, trial, segments)
                if mismatch is not None:
                    self.fail(f"batch divergence: {mismatch}")

        # Fixed scripts: record frame actions, then replay frame-by-frame vs
        # consecutive identical-action chunks in ArenaBatch.
        for profile, trial in (("straight", UNDERPASS), ("underpass", UNDERPASS),
                               ("roofs", ROOFS), ("wall", WALL),
                               ("hops", BOULEVARD)):
            env = Arena(trial)
            actions = []
            while not env.state.end:
                action = control(profile, env)
                actions.append(action)
                env.step(action)
            segments = []
            for action in actions:
                if segments and segments[-1][0] == action and segments[-1][1] < 6:
                    segments[-1] = (action, segments[-1][1] + 1)
                else:
                    segments.append((action, 1))
            mismatch = consistency_mismatch(profile, trial, segments)
            if mismatch is not None:
                self.fail(f"batch divergence: {mismatch}")


if __name__ == "__main__":
    unittest.main()
