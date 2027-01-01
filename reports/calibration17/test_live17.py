import tempfile
import unittest
from live17 import HERE, read, replay, enable, arena
import dynamics5


class Live(unittest.TestCase):
    def test_evidence(self):
        data = read()
        self.assertEqual(sum(r["boost"] for r in data), 6)
        for r in data:
            self.assertLess(abs(r["exit"]-r["land"]), .01)

    def test_reject(self):
        lines = (HERE/"live17.csv").read_text(encoding="utf-8-sig").splitlines()
        with tempfile.TemporaryDirectory() as folder:
            path = type(HERE)(folder)/"data.csv"
            for bad in (lines[:-1], lines[:1]+lines[2:4]+lines[1:2]+lines[4:],
                        lines[:2]+lines[1:2]+lines[3:],
                        [s.replace("492.84758", "nan") for s in lines],
                        [s.replace("491.21847", "601.0") for s in lines]):
                path.write_text("\n".join(bad), encoding="utf8")
                with self.assertRaises(ValueError):
                    read(path)

    @unittest.skipUnless(hasattr(dynamics5, "quick_hop"), "requires hop17.patch")
    def test_known_intervals(self):
        e = enable(arena())
        for r in read():
            with self.subTest(case=r["case"]):
                pre, air, vz = replay(e, r, "fraction")
                self.assertAlmostEqual(pre-air, r["callback"]-r["air"], delta=.001)
                self.assertAlmostEqual(vz-600/144, r["edge_vz"], delta=1)

    @unittest.skipUnless(hasattr(dynamics5, "quick_hop"), "requires hop17.patch")
    def test_same_tick(self):
        e = enable(arena())
        for age, quick in [(.0999, True), (.100, False), (.1001, False)]:
            for boost in (False, True):
                pre, air, vz = replay(e, dict(land=493., ground_s=age, boost=boost), "fraction")
                self.assertAlmostEqual(pre-air, 12. if quick else 0.)
                self.assertAlmostEqual(vz, 271.6*(.865 if quick else 1.))

    @unittest.skipUnless(hasattr(dynamics5, "quick_hop"), "requires hop17.patch")
    def test_air_acceleration_clock_not_required(self):
        from diagnose17 import state
        e = enable(arena())
        for delay in (0, 1, 5, 6, 7):
            state(e, 490)
            e.air_age = None
            for j in range(delay):
                e.step(crouch=True)
            pre = e.vel[1]
            e.step(crouch=True, jump=True)
            self.assertAlmostEqual(pre-e.vel[1], 12 if delay < 6 else 0)
            self.assertAlmostEqual(e.vel[2]+10, 271.6*(.865 if delay < 6 else 1))

    @unittest.skipUnless(hasattr(dynamics5, "quick_hop"), "requires hop17.patch")
    def test_quantization(self):
        e = enable(arena())
        r = read()[8]
        early = replay(e, r, "fraction")
        rounded = replay(e, r, "nearest")
        self.assertAlmostEqual(early[0], rounded[0])
        self.assertAlmostEqual(rounded[1]-early[1], 12.)
        self.assertGreater(rounded[2], early[2])


if __name__ == "__main__":
    unittest.main()
