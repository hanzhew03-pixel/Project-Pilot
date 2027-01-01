from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from brake16 import at_time,l
from evidence16 import check_log,verified_sources


class Observation(unittest.TestCase):
    def test_straddle(self):
        samples=[l.gx.TraceSample(i/60,(i,0,0),(25.*(10-i),0,0),grounded=True)
                 for i in (9,10)]
        result=at_time(samples,.16057)
        self.assertGreater(result.vel[0],0)
        self.assertAlmostEqual(result.vel[0],9.145)
        self.assertIs(at_time(samples,10/60),samples[1])
        for t in (0,.17,float('nan')):
            with self.assertRaises(ValueError):at_time(samples,t)
        with self.assertRaises(ValueError):at_time(samples[::-1],.16)

    def test_boundary_and_partial_frames(self):
        def frame(i):
            return "F r a %d %s "%(i,i/60)+" ".join(["0"]*17)
        valid=["PRE r a jump","T r a jump start 0",*(frame(i) for i in range(1,6)),"T r a jump end 1"]
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"evidence.txt"
            def check(rows):
                p.write_text("".join("[SCRIPT SV] [info] PP_M90 "+s+"\n" for s in rows))
                return check_log(p,[("a","jump")],"r")
            self.assertEqual(check(valid),5)
            src=(p,[("a","jump")],"r")
            with self.assertRaises(ValueError):verified_sources([src,src])
            with self.assertRaises(ValueError):verified_sources([])
            with self.assertRaises(ValueError):verified_sources([src,(p,src[1],"other")])
            frames,records=verified_sources([src])[0]
            p.write_text("")
            self.assertEqual((frames,len(records)),(5,len(valid)))
            for broken in (valid[:-1],valid[:3]+valid[4:],valid+valid,
                           [valid[0]]+valid,valid[:-1]+["T r a jump end 0.01"],
                           valid[:4]+["A r a nan 0 0 0 0 0 0 0 0"]+valid[4:],
                           valid[:4]+[frame(3)[:-1]+"2"]+valid[5:],
                           valid[:4]+["F r"]+valid[4:],valid[:4]+["F r a 3"]+valid[5:],
                           valid[:-1]+["T other a jump end 1"],valid+[frame(6)]):
                with self.assertRaises(ValueError):check(broken)
