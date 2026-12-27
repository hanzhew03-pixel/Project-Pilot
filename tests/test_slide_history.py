import unittest
from tools.slide_history import observed,predict,evaluate


def sample():
    rows=[None]*10
    for i,(tick,v,x) in enumerate(((0,260,0),(6,260,26),(13,393,62),(19,377,100),
                                   (26,356,143),(32,350,177))):
        rows.append(dict(wall_running=False,grounded=i not in (0,5),time_s=tick/60,
                         velocity=[v,0,0],position=[x,0,0],forward=int(i<3),
                         right=0,jump_pressed=i==5))
    return rows


class Burst(unittest.TestCase):
    def test_no_attribution(self):
        r=evaluate(sample())
        self.assertFalse(r["crouch_observed"] or r["training_allowed"] or r["independent"])
        self.assertEqual(r["rise"],133)
        self.assertAlmostEqual(r["decline_per_second"],37*60/13)

    def test_one_impulse(self):
        speeds,d=predict((7,6,7,6),140,170,5)
        self.assertAlmostEqual(speeds[1],400-2*170/60)
        self.assertAlmostEqual(speeds[-1],400-16*170/60)
        self.assertAlmostEqual(d[-1],speeds[-1]/10)

    def test_ruling_out_bad_contact(self):
        for patch in (dict(wall_running=True),dict(forward=0),dict(velocity=[210,0,0])):
            rows=sample()
            rows[11].update(patch)
            with self.assertRaises(ValueError):
                observed(rows)
        with self.assertRaises(ValueError):
            predict((7,6,7,6),140,170,7)
