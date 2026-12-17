import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools.pilot_sim import (
    Action, Batch, Course, Lane, TRACK, RUN_SPEED, _blocked, _move,
)
from tools.sim_probe import benchmark, flight_errors, main


def records(*patches):
    for seq, patch in enumerate(patches):
        row = dict(version=1, session="synthetic", source="server", map="mp_angel_city",
                   seq=seq, time_s=seq * .1, position=[0, 0, 0], velocity=[0, 0, 0],
                   grounded=False, wall_running=False, jump_pressed=False,
                   forward=None, right=None)
        row.update(patch)
        yield json.dumps(row)


class SimTests(unittest.TestCase):
    def test_obstacles_and_spawn_process_equivalence(self):
        single = benchmark(2, 1)
        parallel = benchmark(2, 2)
        self.assertEqual(single["profiles"], parallel["profiles"])
        self.assertEqual(single["ticks"], 1868)
        run, jump, duck = single["profiles"]
        self.assertEqual([(s["end"], s["progress"]) for s in (run, jump, duck)],
                         [("timeout", 208), ("timeout", 518), ("finish", 900)])
        self.assertAlmostEqual(duck["high_fraction"], 201 / 214)
        self.assertEqual(duck["ticks"], 214)

    def test_reset_and_independence(self):
        a, b = Lane(), Lane()
        initial = a.state
        a.step(Action(1))
        self.assertEqual(b.state, initial)
        self.assertNotEqual(a.state, b.state)
        self.assertEqual(a.reset(), initial)

    def test_batch_three_actions_and_independent_reset(self):
        short = Course((0, 0, 0), 1, -160, TRACK.boxes)
        batch = Batch([short, TRACK, TRACK])
        a, b, c = batch.step([Action(1), Action(jump=True), Action(-1)], ticks=6)
        self.assertEqual(a.end, "finish")
        self.assertLess(a.tick, 6)
        self.assertEqual(b.tick, 6)
        self.assertGreater(b.pos[2], 0)
        self.assertLess(c.pos[0], 0)
        with self.assertRaises(ValueError):
            batch.step([None, Action(), None])
        self.assertEqual(batch.states, (a, b, c))
        self.assertEqual(batch.step([None, Action(), Action()])[0], a)
        batch.reset(0)
        self.assertEqual([state.tick for state in batch.states], [0, 7, 7])

    def test_equal_height_landing_on_analytic_tick(self):
        # 2 * 340 / 800 s = 51 / 60 s。验证正负高度及非整数平面。
        for height in (0., 96., -100., 17.3):
            lane = Lane(Course((0, 0, height), 500, height - 300, (
                ((-100, -100, height - 20), (100, 100, height)),)))
            for tick in range(1, 52):
                state = lane.step(Action(jump=tick == 1))
                self.assertEqual(state.grounded, tick == 51)
                t = tick / 60
                self.assertAlmostEqual(state.pos[2], height + 340 * t - 400 * t * t)
            self.assertEqual((state.pos[2], state.vel[2]), (height, 0.))

    def test_roundoff_fix_respects_edges_vertical_direction_and_gaps(self):
        boxes = (((-1., -1., -5.), (1., 1., 0.)),)
        for x, z, dz in ((1., 1., -1. + 1e-14), (0., 1., -1. + 1e-7),
                         (0., 0., 1e-14)):
            p, v = _move((x, 0., z), (0., 0., dz), (0., 0., dz), boxes)
            self.assertGreater(p[2], 0.)
            self.assertEqual(v[2], dz)

    def test_ground_and_jump_edge(self):
        lane = Lane()
        peak = max(lane.step(Action(jump=True)).pos[2] for _ in range(65))
        self.assertAlmostEqual(peak, 72.25, delta=.05)
        self.assertTrue(lane.state.grounded)
        lane.step(Action())
        self.assertFalse(lane.step(Action(jump=True)).grounded)

    def test_diagonal_and_yaw(self):
        lane = Lane()
        for _ in range(14):
            s = lane.step(Action(1, 1, 45))
        self.assertAlmostEqual(s.speed, RUN_SPEED)
        self.assertAlmostEqual(s.vel[0], 0)
        self.assertAlmostEqual(s.vel[1], RUN_SPEED)

    def test_progress_cannot_repeat(self):
        lane = Lane()
        for _ in range(20):
            lane.step(Action(1))
        lane.step(Action())
        for _ in range(12):
            lane.step(Action(-1))
        peak = lane.state.progress
        for _ in range(8):
            s = lane.step(Action(-1))
        self.assertLess(s.pos[0], peak)
        self.assertEqual(s.progress, peak)

    def test_sweep_thin_wall_slides_and_stops_at_corner(self):
        wall = ((1, -10, -2), (1.01, 10, 2))
        end = ((-10, 4, -2), (10, 5, 2))
        args = (0, 0, 0), (10, 5, 0), (600, 300, 0)
        self.assertEqual(_move(*args, [wall]), ((1, 5, 0), (0, 300, 0)))
        self.assertEqual(_move(*args, [end, wall]), ((1, 4, 0), (0, 0, 0)))
        self.assertEqual(_move(*args, [wall, end]), _move(*args, [end, wall]))

    def test_ceiling_forces_crouch_until_clear(self):
        lane = Lane(Course((500, 0, 0), 900, -160, TRACK.boxes))
        for _ in range(15):
            lane.step(Action(1, crouch=True))
        self.assertGreater(lane.state.pos[0], 518)
        self.assertTrue(lane.step(Action(1)).crouched)
        for _ in range(35):
            lane.step(Action(1))
        self.assertFalse(lane.state.crouched)

    def test_fall_end_and_reset(self):
        lane = Lane(Course((0, 0, 0), 200, -10, (((-20, -20, -30), (10, 20, 0)),)))
        while not lane.state.end:
            lane.step(Action(1))
        self.assertEqual(lane.state.end, "fall")
        with self.assertRaises(RuntimeError):
            lane.step(Action())
        self.assertEqual(lane.reset().tick, 0)

    def test_course_and_action_validation(self):
        data = dict(version=1, spawn=TRACK.spawn, finish_x=900, fall_z=-160, boxes=TRACK.boxes)
        self.assertEqual(Course.load(io.StringIO(json.dumps(data))), TRACK)
        for patch in (dict(version=True), dict(fall_z=0), dict(finish_x=float("inf")),
                      dict(spawn=[230, 0, 0]), dict(boxes=[]),
                      dict(boxes=[[[0, 0, 0], [2, 0, 2]]])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                Lane(Course.load(io.StringIO(json.dumps(data | patch))))
        for patch in (dict(forward=True), dict(right=-2), dict(yaw_deg=float("nan")),
                      dict(crouch=1)):
            with self.assertRaises(ValueError):
                Action(**patch)

    def test_seeded_contact_invariant(self):
        rng = random.Random(30)
        for start in (0, 190, 500, 680):
            lane = Lane(Course((start, 0, 0), 900, -160, TRACK.boxes))
            for _ in range(500):
                a = Action(rng.choice((-1, 1)), rng.uniform(-1, 1),
                           rng.uniform(-30, 30), rng.random() < .05, rng.random() < .4)
                state = lane.step(a)
                self.assertFalse(_blocked(state.pos, lane.hulls[state.crouched]))
                if state.end:
                    lane.reset()


class FlightTests(unittest.TestCase):
    def test_ballistic_and_constant_velocity_baseline(self):
        report = flight_errors(records(dict(velocity=[3, 4, 100]),
                                        dict(position=[0, 0, 6], velocity=[6, 8, 20])))
        self.assertEqual(report["eligible"], 1)
        self.assertEqual(report["mae"], dict(z=0, vz=0, constant_z=4, constant_vz=80,
                                             speed=5))

    def test_fixed_ticks_agree_with_irregular_snapshots(self):
        lane = Lane()
        samples = []
        for tick in range(1, 46):
            s = lane.step(Action(1, jump=(tick == 1)))
            if tick in (1, 5, 12, 17, 22, 28, 33, 39, 45):
                samples.append(dict(time_s=tick / 60, position=s.pos, velocity=s.vel))
        report = flight_errors(records(*samples))
        self.assertEqual(report["eligible"], 8)
        self.assertLess(report["mae"]["z"], 1e-10)
        self.assertLess(report["mae"]["vz"], 1e-10)
        self.assertEqual(report["mae"]["speed"], 0)

    def test_excluded_and_unknown(self):
        report = flight_errors(records({}, dict(jump_pressed=True), dict(grounded=None),
                                        dict(wall_running=True), {}, dict(time_s=.6)))
        self.assertEqual(report["skipped"], dict(gap=1, ground_wall_unknown=3, jump_or_unknown=1))
        self.assertEqual(report["pairs"], 5)
        self.assertTrue(all(v is None for v in report["mae"].values()))

    def test_trace_cli_matches_archive_encoding(self):
        lines = list(records({}, dict(position=[0, 0, -4], velocity=[0, 0, -80])))
        expected = flight_errors(lines)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.jsonl"
            for encoding in ("utf-8", "utf-8-sig"):
                path.write_text("\n".join(lines), encoding=encoding)
                output = io.StringIO()
                with patch("sys.argv", ["sim_probe", "--trace", str(path)]), redirect_stdout(output):
                    self.assertEqual(main(), 0)
                self.assertEqual(json.loads(output.getvalue()), expected)

    def test_invalid_trace(self):
        for lines in ([], records({}), records({}, dict(seq=3)),
                      records({}, dict(source="client"))):
            with self.assertRaises(ValueError):
                flight_errors(lines)


if __name__ == "__main__":
    unittest.main()
