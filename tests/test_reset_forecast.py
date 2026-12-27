import unittest
from dataclasses import replace
from tests.test_air_reset import flight
from tools.reset_forecast import project,replay,CANDIDATE
from tools.motion_bench import maneuver,measure


def path():
    rows=flight()
    for t in (.56,.66):
        rows.append(dict(time_s=t+20,position=[300*t,0,20+240*t-300*t*t],
                         velocity=[300,0,240-600*t],grounded=False,wall_running=False,jump_pressed=False))
    return rows


class Forecast(unittest.TestCase):
    def test_only_air_jump(self):
        p=replace(CANDIDATE,air_takeoff=240)
        for action in ("wall_kick","jump","freefall"):
            self.assertEqual(maneuver(action,CANDIDATE),maneuver(action,p))
        old=measure("double_jump",maneuver("double_jump",CANDIDATE))
        new=measure("double_jump",maneuver("double_jump",p))
        self.assertAlmostEqual(old["second_impulse"]-new["second_impulse"],100)

    def test_one_edge(self):
        p=replace(CANDIDATE,air_takeoff=240)
        frames=replay(6,-200,p,2)
        self.assertAlmostEqual(frames[1][1],-220)
        self.assertAlmostEqual(frames[2][1],230)
        self.assertAlmostEqual(frames[5][1],200)
        self.assertEqual(CANDIDATE.air_takeoff,340)

    def test_predict(self):
        r=project(path())
        self.assertEqual(r["forecast_points"],6)
        self.assertEqual(r["edge_tick"],3)
        self.assertFalse(r["independent"] or r["training_allowed"])
        self.assertLess(r["profiles"]["reset_240"][1]["height_mae"],4)
        self.assertGreater(r["profiles"]["gravity_only"][1]["height_mae"],30)

    def test_phase_fixed_without_optimizing_future(self):
        rows=path()
        r=project(rows)
        rows[-1]["position"][2]+=50
        shifted=project(rows)
        self.assertEqual(r["edge_tick"],shifted["edge_tick"])
        self.assertNotEqual(r["profiles"],shifted["profiles"])

    def test_invalid(self):
        for value in (True,None,-1,0,5001,float("inf"),float("nan")):
            with self.assertRaises(ValueError):
                replace(CANDIDATE,air_takeoff=value)
        with self.assertRaises(ValueError):
            project(path()[:-1])
        rows=path()
        rows[-1]["time_s"]+=.004
        with self.assertRaises(ValueError):
            project(rows)
