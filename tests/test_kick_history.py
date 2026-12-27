import unittest
from math import sin,cos
from tools.kick_history import resolve,evaluate,held_probe,replace,CANDIDATE


def edge(angle,speed=300):
    def xy(t,n):
        return [t*cos(angle)-n*sin(angle),t*sin(angle)+n*cos(angle)]
    a=dict(grounded=True,wall_running=True,jump_pressed=False,time_s=0,
           position=[0,0,200],velocity=xy(speed,0)+[0])
    b=dict(grounded=False,wall_running=False,jump_pressed=True,time_s=.1,
           position=xy(.05*speed+16,.05*205)+[210.75],velocity=xy(320,205)+[200])
    return [a,b]


class KickHistory(unittest.TestCase):
    def test_rotation(self):
        for angle in (-1.1,0,2.74):
            r=resolve(*edge(angle))
            self.assertAlmostEqual(r["normal"],205)
            self.assertAlmostEqual(r["vertical"],230)
            self.assertAlmostEqual(r["tangent"],320)
            self.assertAlmostEqual(r["tangent_residual"],0)

    def test_identifiability(self):
        with self.assertRaises(ValueError):
            resolve(*edge(0,0))
        for change in (dict(grounded=True),dict(velocity=[320,0,200]),
                       dict(position=[20,-1,0]),dict(jump_pressed=False)):
            a,b=edge(0)
            b.update(change)
            with self.assertRaises(ValueError):
                resolve(a,b)

    def test_separate_entry(self):
        r=evaluate(edge(.2,160))
        self.assertEqual(r["one_step"]["held"]["fresh"],0)
        self.assertEqual(r["one_step"]["held"]["probe_kicks"],1)
        self.assertEqual(r["one_step"]["raised"]["probe_kicks"],0)
        self.assertFalse(r["training_allowed"])

    def test_threshold(self):
        p=replace(CANDIDATE,held_kick_min=150)
        self.assertIsNone(held_probe(p,149.99))
        self.assertIsNotNone(held_probe(p,150))
        self.assertIsNone(held_probe(CANDIDATE,179.99))
