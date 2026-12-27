from unittest import TestCase
from tools.profile_transfer import episode,scene,VARIANTS


class Transfer(TestCase):
    def test_scalar(self):
        r=episode(("steps",True,20,54,"edge"))
        state=scene().play("steps",True,physics=VARIANTS["edge"])
        self.assertEqual((r["ticks"],r["outcome"]),(state.tick,state.end))
        self.assertEqual(r["gates"],len(state.entries))

    def test_street_control(self):
        trace=[]
        r=episode(("b17_arcade",False,15,42,"public"),trace)
        self.assertEqual(r["group"],"street")
        self.assertEqual(r["outcome"],"finish")
        self.assertEqual(len(trace),r["decisions"])
        self.assertEqual(trace[-1][1].tick,r["ticks"])
        self.assertEqual(r["jump"]+r["double"]+r["wall"]+r["slide"],0)

    def test_bad_rate(self):
        with self.assertRaises(ValueError):
            episode(("steps",False,11,42,"public"))
