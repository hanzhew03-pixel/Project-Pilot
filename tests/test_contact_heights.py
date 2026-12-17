import math
import unittest

from tools.pilot_sim import (
    Action, Course, DT, GRAVITY, HZ, RADIUS, RUN_SPEED, STANDING, State,
    TAKEOFF, _blocked, _expanded, _move, _supported, Lane,
)


def crossing_times(delta, v0=TAKEOFF, gravity=GRAVITY):
    disc = v0 * v0 - 2 * gravity * delta
    if disc <= 0:
        raise ValueError("no crossing")
    root = math.sqrt(disc)
    return (v0 - root) / gravity, (v0 + root) / gravity


def platform_course(delta):
    # Original layout: wide takeoff pad left, wide high/low landing pad right.
    # Boxes are separated by 40 units (> 2 * RADIUS) and do not overlap.
    return Course(
        (-300.0, 0.0, 0.0), 5000.0, -500.0,
        (
            ((-600.0, -60.0, -60.0), (-200.0, 60.0, 0.0)),
            ((-160.0, -100.0, -120.0), (2000.0, 100.0, float(delta))),
        ),
    )


def height_case(delta):
    lane = Lane(platform_course(delta))
    for _ in range(13):
        lane.step(Action(1))
    launch = lane.state
    launch_z = lane.course.spawn[2]
    launch_x = launch.pos[0]
    vx = launch.vel[0]
    if (launch.tick != 13 or abs(vx - RUN_SPEED) > 1e-9
            or not launch.grounded or launch.vel[2] != 0 or launch.pos[2] != launch_z):
        return dict(delta=delta, first_mismatch_tick=launch.tick,
                    reason="launch prep mismatch", launch=launch)
    _, t_cross = crossing_times(delta)
    predicted_step = math.ceil(t_cross * HZ - 1e-9)
    states = []
    state = None
    for step in range(1, 80):
        state = lane.step(Action(1, jump=step == 1))
        states.append(state)
        if state.grounded:
            break
    first_ground = len(states) if state and state.grounded else None
    if first_ground != predicted_step:
        return dict(delta=delta, first_mismatch_tick=launch.tick + min(first_ground or predicted_step, predicted_step),
                    reason="first grounded step mismatch",
                    expected=predicted_step, actual=first_ground)
    for step, st in enumerate(states[:-1], 1):
        t = step * DT
        expected_z = launch_z + TAKEOFF * t - GRAVITY * t * t / 2
        expected_vz = TAKEOFF - GRAVITY * t
        expected_x = launch_x + vx * t
        if (st.grounded or abs(st.pos[2] - expected_z) > 1e-7
                or abs(st.vel[2] - expected_vz) > 1e-7
                or abs(st.pos[0] - expected_x) > 1e-7):
            return dict(
                delta=delta, first_mismatch_tick=st.tick,
                reason="pre-contact analytic mismatch",
                expected=(expected_x, expected_z, expected_vz),
                actual=(st.pos[0], st.pos[2], st.vel[2]),
                launch_x=launch_x, vx=vx,
            )
    last = states[-1]
    step_t = first_ground * DT
    expected_contact_x = launch_x + vx * t_cross
    expected_step_x = launch_x + vx * step_t
    if (not last.grounded or abs(last.pos[2] - delta) > 1e-9
            or last.vel[2] != 0.0
            or abs(last.pos[0] - expected_step_x) > 1e-7):
        return dict(
            delta=delta, first_mismatch_tick=last.tick,
            reason="contact state mismatch",
            expected=(expected_step_x, float(delta), 0.0),
            actual=(last.pos[0], last.pos[2], last.vel[2]),
        )
    step_ahead = step_t - t_cross
    if not (-1e-12 <= step_ahead < DT + 1e-12):
        return dict(delta=delta, first_mismatch_tick=last.tick,
                    reason="continuous crossing outside landing step",
                    step_ahead=step_ahead)
    # Step-end x and continuous intersection differ only by normal sampling
    # discretization; never treat this bounded offset as a contact failure.
    x_offset = abs(last.pos[0] - expected_contact_x)
    if x_offset > abs(vx) * DT + 1e-7:
        return dict(delta=delta, first_mismatch_tick=last.tick,
                    reason="step-end vs continuous x exceed one step",
                    x_offset=x_offset)
    hull = lane.hulls[0]
    landing = hull[1]
    margin_x = min(last.pos[0] - landing[0][0], landing[1][0] - last.pos[0])
    margin_y = min(last.pos[1] - landing[0][1], landing[1][1] - last.pos[1])
    if margin_x <= RADIUS or margin_y <= RADIUS or _blocked(last.pos, hull):
        return dict(delta=delta, first_mismatch_tick=last.tick,
                    reason="support margin insufficient or blocked",
                    margin_x=margin_x, margin_y=margin_y)
    # Analytic side-clearance: crossing the landing pad's expanded left edge
    # happens while the feet are strictly above the raised pad top.
    edge_x = landing[0][0]
    t_edge = (edge_x - launch_x) / vx
    z_edge = TAKEOFF * t_edge - GRAVITY * t_edge * t_edge / 2
    if z_edge <= delta + 0.5:
        return dict(delta=delta, first_mismatch_tick=last.tick,
                    reason="would hit landing platform side",
                    t_edge=t_edge, z_edge=z_edge)
    return dict(
        delta=delta, predicted_step=predicted_step, first_ground=first_ground,
        t_cross_ticks=t_cross * HZ, grounded_state=last,
        step_ahead=step_ahead, x_offset=x_offset,
        continuous_contact_x=expected_contact_x,
        margin_x=margin_x, margin_y=margin_y,
        edge_time=t_edge, edge_z=z_edge,
    )


class ContactHeightTests(unittest.TestCase):
    def test_arena_land_matches_integer_trajectory(self):
        from tools.urban_arena import Arena, Trial

        # 固定 60 Hz、340、800 的独立基线。9*z(n) = n*(51-n)，只取下降段。
        for height in range(-48, 49):
            with self.subTest(height=height):
                targets = tuple((str(x), (x, 0, height)) for x in (200, 400, 600, 800))
                env = Arena(Trial(platform_course(height), targets))
                for _ in range(13):
                    env.step(Action(1))
                x0 = env.state.pos[0]
                self.assertTrue(env.state.grounded)
                n = next(i for i in range(26, 80) if i * (51 - i) <= 9 * height)
                for i in range(1, n + 1):
                    state = env.step(Action(1, jump=i == 1))
                    self.assertEqual(state.grounded, i == n)
                    self.assertEqual("land" in state.events, i == n)
                self.assertAlmostEqual(state.pos[0], x0 + 260 * n / 60)
                self.assertEqual((state.pos[2], state.vel[2]), (height, 0))
                self.assertNotIn("land", env.step(Action(1)).events)

    def test_flat_and_high_low_platform_height_differences(self):
        for delta in (0, 8, -8, 24, -24, 48, -48):
            with self.subTest(delta=delta):
                result = height_case(delta)
                self.assertNotIn("first_mismatch_tick", result, msg=result)
                self.assertEqual(result["first_ground"],
                                 result["predicted_step"])
                self.assertEqual(result["grounded_state"].pos[2], float(delta))
                self.assertEqual(result["grounded_state"].vel[2], 0.0)
                self.assertGreater(result["margin_x"], RADIUS)
                self.assertGreater(result["margin_y"], RADIUS)
                self.assertGreater(result["edge_z"], delta + 0.5)
        # delta 0 lands exactly on an integer tick; other heights are between
        # ticks and resolve on the next step (normal sweep/rounding behavior).
        exact = height_case(0)
        self.assertAlmostEqual(exact["t_cross_ticks"], 51.0, places=9)
        self.assertEqual(exact["first_ground"], 51)
        for delta in (8, -8, 24, -24, 48, -48):
            result = height_case(delta)
            self.assertGreater(result["t_cross_ticks"] % 1.0, 1e-6)
            self.assertLess(result["t_cross_ticks"] % 1.0, 1.0 - 1e-6)
            self.assertEqual(result["first_ground"],
                             math.ceil(result["t_cross_ticks"] - 1e-9))
            self.assertGreaterEqual(result["step_ahead"], 0.0)
            self.assertLess(result["step_ahead"], DT)

    def test_flat_ground_negative_coordinates_and_exact_tick(self):
        height = -25.5
        boxes = (((-500.0, -500.0, height - 20.0),
                  (500.0, 500.0, height)),)
        lane = Lane(Course((-340.0, -220.0, height), 1000.0,
                           height - 200.0, boxes))
        start = lane.state
        self.assertTrue(start.grounded)
        self.assertFalse(_blocked(start.pos, lane.hulls[0]))
        for tick in range(1, 51):
            state = lane.step(Action(jump=tick == 1))
            x, y, z = state.pos
            self.assertFalse(state.grounded)
            self.assertEqual((x, y), (-340.0, -220.0))
            t = tick * DT
            self.assertAlmostEqual(
                z, height + TAKEOFF * t - GRAVITY * t * t / 2, places=7)
            self.assertAlmostEqual(
                state.vel[2], TAKEOFF - GRAVITY * t, places=7)
        landed = lane.step(Action())
        self.assertTrue(landed.grounded)
        self.assertEqual(landed.tick, 51)
        self.assertEqual(landed.pos, (-340.0, -220.0, height))
        self.assertEqual(landed.vel, (0.0, 0.0, 0.0))
        self.assertTrue(_supported(landed.pos, lane.hulls[0]))

    def test_platform_edge_open_support_has_no_ground(self):
        boxes = (((-100.0, -100.0, -20.0), (100.0, 100.0, 0.0)),)
        lane0 = Lane(Course((0.0, 0.0, 0.0), 500.0, -500.0, boxes))
        hull = lane0.hulls[0]
        for x, should_ground in ((111.9, True), (112.0, False), (112.1, False)):
            with self.subTest(x=x):
                lane = Lane(Course((0.0, 0.0, 0.0), 500.0, -500.0, boxes))
                lane.state = State((x, 0.0, 2.0), (0.0, 0.0, -240.0),
                                   False, False, False, 0, 0.0, "")
                first = lane.step(Action())
                if should_ground:
                    self.assertTrue(first.grounded)
                    self.assertEqual(first.pos, (x, 0.0, 0.0))
                    self.assertEqual(first.vel[2], 0.0)
                    self.assertTrue(_supported(first.pos, hull))
                else:
                    self.assertFalse(first.grounded)
                    self.assertFalse(_supported((x, 0.0, 0.0), hull))
                    for _ in range(4):
                        state = lane.step(Action())
                    self.assertFalse(state.grounded)
                    self.assertLess(state.pos[2], 0.0)
                    self.assertLess(state.vel[2], 0.0)

    def test_rising_pass_beside_high_platform_is_not_contact(self):
        boxes = (((-100.0, -100.0, -40.0), (100.0, 100.0, 20.0)),)
        for x in (-112.5, -112.0):
            with self.subTest(x=x):
                lane = Lane(Course((-200.0, 0.0, 0.0), 500.0, -500.0, boxes))
                lane.state = State((x, 0.0, 0.0), (0.0, 0.0, 300.0),
                                   False, False, False, 0, 0.0, "")
                top_tick = None
                for tick in range(1, 25):
                    state = lane.step(Action())
                    t = tick * DT
                    self.assertFalse(state.grounded)
                    self.assertAlmostEqual(
                        state.pos[2], 300.0 * t - GRAVITY * t * t / 2,
                        places=7)
                    self.assertAlmostEqual(
                        state.vel[2], 300.0 - GRAVITY * t, places=7)
                    if state.pos[2] > 20.0 and top_tick is None:
                        top_tick = tick
                self.assertIsNotNone(top_tick)
                self.assertFalse(_blocked((x, 0.0, 20.0), lane.hulls[0]))

    def test_low_ceiling_head_collision_and_rebound(self):
        floor = ((-500.0, -500.0, -20.0), (500.0, 500.0, 0.0))
        ceiling = ((-100.0, -100.0, 100.0), (100.0, 100.0, 120.0))
        lane = Lane(Course((0.0, 0.0, 0.0), 500.0, -500.0, (floor, ceiling)))
        limit = 100.0 - STANDING  # 36; expanded ceiling underside
        disc = TAKEOFF * TAKEOFF - 2.0 * GRAVITY * limit
        t_hit = (TAKEOFF - math.sqrt(disc)) / GRAVITY
        expected_hit_step = math.ceil(t_hit * HZ - 1e-9)
        states = []
        for tick in range(1, 20):
            state = lane.step(Action(jump=tick == 1))
            states.append(state)
        hit = states[expected_hit_step - 1]
        self.assertEqual(hit.pos[2], limit)
        self.assertEqual(hit.vel[2], 0.0)
        self.assertFalse(hit.grounded)
        self.assertEqual(max(s.pos[2] for s in states), limit)
        before = states[expected_hit_step - 2]
        self.assertGreater(before.pos[2], 0.0)
        self.assertLess(before.pos[2], limit)
        self.assertGreater(before.vel[2], 0.0)
        after = states[expected_hit_step]
        self.assertLess(after.vel[2], 0.0)
        self.assertLess(after.pos[2], limit)
        self.assertFalse(_blocked((0.0, 0.0, limit), lane.hulls[0]))

    def test_high_speed_diagonal_grazing_corner(self):
        box = ((-12.0, -12.0, -10.0), (12.0, 12.0, 0.0))
        start = (-30.0, 0.0, 10.0)
        for offset, hit in ((1e-6, False), (-1e-6, True)):
            with self.subTest(offset=offset):
                delta = (84.0 + 2.0 * offset, 20.0, -20.0)
                velocity = (delta[0] / DT, delta[1] / DT, delta[2] / DT)
                pos, vel = _move(start, delta, velocity, [box])
                continuous = (
                    start[0] + 0.5 * delta[0], start[1] + 0.5 * delta[1], 0.0)
                self.assertGreater(pos[0], box[1][0])  # moves past corner
                if not hit:
                    self.assertEqual(pos, (start[0] + delta[0],
                                           start[1] + delta[1],
                                           start[2] + delta[2]))
                    self.assertEqual(vel, velocity)
                else:
                    self.assertEqual(pos[2], 0.0)
                    self.assertEqual(vel[2], 0.0)
                    self.assertEqual(vel[:2], velocity[:2])
                    self.assertEqual(pos[:2], (start[0] + delta[0],
                                               start[1] + delta[1]))
                    # Step-end differs from continuous top contact by the
                    # normal remainder horizontal motion within the same step.
                    self.assertGreater(abs(pos[0] - continuous[0]), 0.0)
                    self.assertLessEqual(abs(pos[0] - continuous[0]),
                                         abs(delta[0]))
                    self.assertEqual(pos[1], start[1] + delta[1])


if __name__ == "__main__":
    unittest.main()
