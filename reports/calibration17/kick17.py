"""Standalone projection-only regression on a synthetic wall and sanitized kick edges."""
from diagnose17 import HERE, CONFIG, arena
import csv
import json
import math
import tempfile
from pathlib import Path
from statistics import mean
import unittest


def make(minimum=None):
    e = arena()
    if minimum is not None:
        cfg = json.loads(CONFIG.with_name("config_motion_90_v1_frozen.json").read_bytes())
        cfg["kick_projection_min"] = minimum
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"trial.json"
            p.write_text(json.dumps(cfg))
            e.reload(p)
    return e


def step(e, yaw, pitch=0., direction=(1,0), sign=1):
    e.reset([83.98,0,50])
    e.vel[:] = [0,sign*340,-30]
    opts = dict(wall_side=(1,0,0),view_pitch=pitch,view_yaw=yaw)
    e.step(direction,**opts)
    before = e.vel[1]
    e.step(direction,jump=True,**opts)
    if "kick" not in e.events:
        raise ValueError("missing wall kick")
    return sign*(e.vel[1]-before), e.vel[0], e.vel[2]


def errors():
    base, candidate = make(), make(.93)
    with (HERE/"projection17.csv").open() as f:
        for row in csv.DictReader(f):
            yaw = 90+math.degrees(math.atan2(float(row["outward"]),float(row["forward"])))
            a,b = step(base,yaw),step(candidate,yaw)
            gain = float(row["gain"])
            yield row["set"], abs(a[0]-gain), abs(b[0]-gain), max(abs(a[i]-b[i]) for i in (1,2))


class Projection(unittest.TestCase):
    def test_observations(self):
        rows = list(errors())
        self.assertEqual(len(rows),60)
        for group,old,new,change in rows:
            self.assertAlmostEqual(change,0.)
            self.assertLess(new,.01)

    def test_validation(self):
        for value in (.9299,1.001,False,float("inf"),"missing"):
            with self.assertRaises(ValueError):
                make(value)

    def test_guards(self):
        base, candidate = make(),make(.93)
        for args in ((65.,),(116.,),(102.,5.),(100.,0.,(.5,0))):
            self.assertEqual(step(base,*args),step(candidate,*args))

    def test_sign_and_boundary(self):
        e = make(.93)
        for sign in (1,-1):
            for f in (1.,.98,.930001):
                yaw = sign*(90+math.degrees(math.acos(f)))
                self.assertAlmostEqual(step(e,yaw,sign=sign)[0],80*f)


if __name__ == "__main__":
    data = list(errors())
    for group in ("prior","current"):
        rows = [q for q in data if q[0]==group]
        print(group,len(rows),*(round(mean(r[i] for r in rows),5) for i in range(1,4)))
    unittest.main()
