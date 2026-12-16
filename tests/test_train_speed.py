import json
import math
import unittest
from tools.train_speed import train


def fixture(moving=True):
    for i in range(400):
        speed = 100 + 80*math.sin(i/10) if moving else 0
        yield json.dumps(dict(version=1,session="fixture",source="server",
            map="mp_angel_city",seq=i,time_s=i/20,position=[0,0,0],
            velocity=[speed,0,0],grounded=True,wall_running=None,
            jump_pressed=None,forward=None,right=None))


class SpeedTests(unittest.TestCase):
    def test_fit(self):
        log = []
        model = train(fixture(), log.append)
        self.assertEqual(len(log), 10)
        self.assertLess(log[-1]["val_rmse"], log[-1]["baseline_rmse"])
        self.assertEqual(log[0]["train_pairs"], 314)
        self.assertEqual(log[0]["val_pairs"], 74)
        self.assertEqual(model, train(fixture(), lambda _: None))

    def test_reject(self):
        for lines in ([],fixture(False),list(fixture())[:100],
                      list(fixture())[:320]+list(fixture(False))[320:],
                      list(fixture())+["{}"]):
            with self.assertRaises(ValueError):
                train(lines, self.fail)
