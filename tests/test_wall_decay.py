from unittest import TestCase
from tools.wall_decay import replay,command,evaluate,COAST


def window():
    return [dict(wall_running=True,grounded=True,forward=int(i>2),right=0,time_s=i*.1,
                 position=[20*i,0,0],velocity=[210,0,20]) for i in range(5)]


class Decay(TestCase):
    def test_transition(self):
        for phase,actions in (("early",[1]*7),("middle",[0]*3+[1]*4),("late",[0]*7)):
            self.assertEqual([command(0,1,i,7,phase).forward for i in range(1,8)],actions)

    def test_include_lost(self):
        scores=evaluate(window())["models"]
        self.assertEqual(scores["combined"]["middle"]["lost"],0)
        self.assertEqual(scores["reference"]["middle"]["lost"],4)
        self.assertEqual(scores["reference"]["middle"]["samples"],4)

    def test_reject(self):
        for patch in (dict(time_s=.31),dict(wall_running=False),dict(right=1)):
            w=window()
            w[3].update(patch)
            with self.assertRaises(ValueError):
                replay(w,COAST)
        with self.assertRaises(ValueError):
            replay(window(),COAST,age=0)
