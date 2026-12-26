import unittest
from tools.stream_panel import scene,measure,plan
from tools.floor_offsets import compare
from tools.parkour import Parkour,Keys


class FloorOffsets(unittest.TestCase):
    def test_reject(self):
        for bad in [None,True,0,65,54.,-5]:
            with self.assertRaises(ValueError):
                Parkour(floor_distance=bad)

    def test_floor_only(self):
        near=Parkour(floor_distance=42)
        far=Parkour(floor_distance=54)
        different=False
        for _ in range(70):
            a=near.step(Keys(w=True),ticks=1)[0]
            b=far.step(Keys(w=True),ticks=1)[0]
            different|=a.pop("floor")!=b.pop("floor")
            self.assertEqual(a,b)
            self.assertEqual(near.env.state,far.env.state)
        self.assertTrue(different)

    def test_spatial_agreement(self):
        for d in (1,42,54,64):
            a,yaw=scene().runner("steps",floor_distance=d)
            b,_=scene().runner("steps",floor_distance=d,indexed=False)
            self.assertEqual(a.reset(yaw),b.reset(yaw))
            for _ in range(24):
                self.assertEqual(a.step(Keys(w=True)),b.step(Keys(w=True)))

    def test_low_support_reproduction(self):
        case=plan()[33]
        result=compare((33,case,[42,54]))["profiles"]
        self.assertEqual(result["54"],measure(33,case,"combined"))
        self.assertGreater(result["54"]["low"],0)
        self.assertEqual(result["42"]["low"],0)
        self.assertEqual(result["42"]["end"],"finish")
