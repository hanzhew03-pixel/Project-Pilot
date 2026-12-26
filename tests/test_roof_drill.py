"""Analytic and controller checks for the original roof sandbox."""
from math import ceil, isfinite
import json
from pathlib import Path
import unittest

from tools.pilot_sim import Action, HZ
from tools.roof_drill import RoofDrill, PROFILES, CANDIDATE, attempt, jump_check, rooftops
from tools.urban_arena import Arena, BOULEVARD, Physics, PUBLIC, LEGACY


class RoofTests(unittest.TestCase):
    def test_reference_vectors(self):
        vectors = json.loads(Path(__file__).with_name("roof_windows.json").read_bytes())
        profiles = {(p.gravity, p.ground_takeoff): p for p in PROFILES.values()}
        self.assertEqual({(r["g"], r["v0"], r["tick"]) for r in vectors},
                         {(g,v,t) for g,v in profiles for t in (1,10,20,30)})
        for row in vectors:
            env = Arena(BOULEVARD, physics=profiles[row["g"], row["v0"]])
            for i in range(row["tick"]):
                state = env.step(Action(jump=i == 0))
            self.assertAlmostEqual(state.pos[2], row["z"], delta=1e-5)
            self.assertAlmostEqual(state.vel[2], row["vz"], delta=1e-5)

    def test_baseline_unchanged(self):
        self.assertEqual((PUBLIC.gravity, LEGACY.gravity), (750., 800.))
        self.assertEqual((PUBLIC.ground_takeoff, LEGACY.ground_takeoff), (340, 340))
        self.assertNotEqual(PUBLIC, CANDIDATE)
        for invalid in (0, -1, True, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                Physics(ground_takeoff=invalid)

    def test_scalar_solution(self):
        for physics in PROFILES.values():
            report = jump_check(physics)
            g, v = physics.gravity, physics.ground_takeoff
            self.assertEqual(report["land_tick"], ceil(2*v/g*HZ))
            self.assertAlmostEqual(report["max_error"], 0)
            self.assertLessEqual(abs(report["apex"]-v*v/(2*g)), g/(8*HZ*HZ)+1e-6)

    def test_seed_contract(self):
        self.assertEqual(rooftops(98), rooftops(98))
        self.assertNotEqual(rooftops(98), rooftops(99))
        for invalid in (0, 401, True, float("inf")):
            with self.assertRaises(ValueError):
                rooftops(0, gap=invalid)

    def test_mirror(self):
        # For fixed gaps, widths can differ. Mirror only the first free steps.
        a, b = RoofDrill(), RoofDrill(reverse=True)
        for i in range(14):
            action = Action(.6, .12, 12, jump=i==3)
            for drill in (a,b):
                obs, _, _, _ = drill.step(action)
                self.assertTrue(all(isfinite(v) for v in obs))
                self.assertEqual(len(obs), 10)
            self.assertEqual(a.env.state.vel[0], -b.env.state.vel[0])
            self.assertEqual(a.env.state.vel[1:], b.env.state.vel[1:])

    def test_reset_loss_and_terminal(self):
        d = RoofDrill(gap=400)
        start = d.reset()
        for _ in range(400):
            _, credit, done, info = d.step(Action(1))
            if done:
                break
        self.assertTrue(done)
        self.assertEqual((credit, info["end"]), (-1, "fall"))
        with self.assertRaises(RuntimeError):
            d.step(Action())
        self.assertEqual(start, d.reset())

    def test_all_landings(self):
        for rev in (True, False):
            d = RoofDrill(seed=3, reverse=rev)
            obs = d.reset()
            total = 0
            for _ in range(1000):
                obs, reward, done, info = d.step(Action(1, jump=obs[7] == 1 and 0 <= obs[3] <= 45))
                total += reward
                if done:
                    break
            self.assertEqual((total, info["end"]), (4, "finish"))

    def test_hard_negatives(self):
        for profile in PROFILES:
            self.assertEqual(attempt(0, profile=profile, gap=160)[0], "finish")
            self.assertEqual(attempt(0, profile=profile, gap=300)[0], "fall")
        self.assertEqual(attempt(0, profile="public", gap=220)[0], "fall")
        self.assertEqual(attempt(0, profile="single_jump_candidate", gap=220)[0], "finish")
