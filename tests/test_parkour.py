from dataclasses import replace
import unittest

from tools.parkour import Keys, Parkour, _ray, guide, rooftops, run
from tools.urban_arena import Arena, LEGACY, PUBLIC
from tools.pilot_sim import Action


class ParkourTests(unittest.TestCase):
    def test_mirrors_and_spawn_angles(self):
        for side in (-1, 1):
            for yaw in (-45, 0, 45):
                r = run(side, yaw)
                self.assertEqual((r["end"], r["gates"], r["jumps"], r["lands"]),
                                 ("finish", 5, 3, 3))
                self.assertLess(r["ticks"], 540)

    def test_controls_matter(self):
        for key, count in (("yaw", 3), ("duck", 2), ("jump", 1), ("w", 0)):
            value = 0. if key == "yaw" else False
            result = run(policy=lambda o: replace(guide(o), **{key: value}))
            self.assertEqual(result["gates"], count)
            self.assertNotEqual(result["end"], "finish")

    def test_physics_isolation(self):
        for profile, gravity, accel in ((PUBLIC, 750, 500), (LEGACY, 800, 400)):
            sim = Parkour(physics=profile)
            sim.step(Keys(jump=True), 1)
            obs, _, _, _ = sim.step(Keys(d=True), 1)
            self.assertAlmostEqual(obs["velocity"][2], 340 - gravity * 2 / 60)
            self.assertAlmostEqual(obs["velocity"][1], accel / 60)
        self.assertEqual(Arena(rooftops()).physics, LEGACY)

    def test_grace_is_only_for_walking_off(self):
        for delay in (0, 11, 12):
            env = Parkour().env
            while env.state.grounded:
                env.step(Action(1))
            self.assertEqual(env.state.grace, 12)
            for _ in range(delay):
                env.step(Action())
            s = env.step(Action(jump=True))
            self.assertEqual(s.events, ("jump",) if delay < 12 else ("air_jump",))
            self.assertEqual(s.air_jump, delay < 12)
            self.assertEqual(s.grace, 0)
        self.assertFalse(Parkour().env.step(Action(jump=True)).grace)

    def test_view_and_local_axes(self):
        sim = Parkour()
        obs = sim.reset(90)
        self.assertAlmostEqual(obs["goal"][1], -230)
        sim.step(Keys(w=True), 1)
        self.assertGreater(sim.env.state.vel[1], 0)
        sim.reset(179)
        sim.step(Keys(yaw=1, pitch=-1), 30)
        self.assertEqual((sim.yaw, sim.pitch), (-1., -85.))
        self.assertLess(sim.observe()["depth"][1], 60)
        sim.reset()
        self.assertEqual(sim.step(Keys(w=True, s=True, a=True, d=True))[0]["speed"], 0)

    def test_repeat_and_terminal(self):
        sim = Parkour()
        initial = sim.reset()
        obs, total, done = initial, 0., False
        while not done:
            obs, reward, done, _ = sim.step(guide(obs))
            total += reward
        self.assertGreater(total, 4)
        with self.assertRaises(RuntimeError):
            sim.step(Keys())
        self.assertEqual(sim.reset(), initial)
        action = Keys(w=True, yaw=.2, jump=True)
        sim.step(action, 6)
        ref = sim.env.state
        sim.reset()
        for _ in range(6):
            sim.step(action, 1)
        self.assertEqual(ref, sim.env.state)

    def test_ray_inside_and_on_face(self):
        boxes = (((0, 0, 0), (10, 10, 10)),)
        self.assertEqual(_ray((5, 5, 5), (1, 0, 0), boxes), 0)
        self.assertEqual(_ray((0, 5, 5), (1, 0, 0), boxes), 0)
        self.assertEqual(_ray((0, 5, 5), (-1, 0, 0), boxes), 256)
        self.assertEqual(_ray((-5, 5, 5), (1, 0, 0), boxes), 5)

    def test_duck_through_entire_canopy(self):
        sim = Parkour()
        obs = sim.reset()
        regions = set()
        while not sim.env.state.end:
            x = sim.env.state.pos[0]
            if 698 < x < 812:
                self.assertFalse(obs["can_stand"])
                self.assertTrue(guide(obs).duck)
                if 710 < x < 800:
                    regions.add("inside")
                    self.assertEqual(obs["high"], 0)
                elif x > 800:
                    regions.add("overhang")
                    self.assertGreater(obs["high"], 55)
            elif 813 < x < 850:
                regions.add("clear")
                self.assertTrue(obs["can_stand"])
                self.assertFalse(guide(obs).duck)
            obs, _, _, _ = sim.step(guide(obs))
        self.assertEqual(regions, {"inside", "overhang", "clear"})

    def test_bad_action(self):
        for kw in (dict(yaw=2), dict(pitch=float("nan")), dict(w=1)):
            with self.assertRaises(ValueError):
                Keys(**kw)
