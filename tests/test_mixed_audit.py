from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
from tools.mixed_audit import contact,prefix,summarize,records,LIMIT


def line(i):
    return json.dumps(dict(version=1,session="test",source="server",map="mp_angel_city",
        seq=i,time_s=100+i*.1,grounded=False,wall_running=False,position=[0,0,0],
        velocity=[0,0,0],jump_pressed=False,forward=0,right=0))


class Mixed(TestCase):
    def test_split(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"data.txt"
            p.write_bytes(("".join(line(i)+"\n" for i in range(214))).encode()+b"\xff")
            self.assertEqual(len(records(prefix(p))),214)
            self.assertEqual(LIMIT,214)
            p.write_bytes(b"{}\n")
            with self.assertRaises(ValueError):
                list(prefix(p))

    def test_no_extra_yield(self):
        def stream():
            for i in range(LIMIT):
                yield line(i)
            raise AssertionError("crossed split")
        self.assertEqual(len(records(stream())),LIMIT)
        with self.assertRaises(ValueError):
            records([line(0)])

    def test_overlap(self):
        d=[json.loads(line(i)) for i in range(6)]
        d[1].update(grounded=True,wall_running=True)
        d[2].update(grounded=True,wall_running=True)
        d[3].update(jump_pressed=True,velocity=[500,0,0])
        d[4].update(grounded=True)
        r=summarize(d)
        self.assertEqual(r["wall_ground_overlap"],2)
        self.assertEqual(r["ground_edges"],dict(air_to_floor=1,air_to_wall=1))
        self.assertEqual(r["jump_after"],dict(wall=1))
        self.assertEqual(r["over_ten_percent"],1)
        self.assertAlmostEqual(r["best_peak_similarity"],.86)

    def test_unknown(self):
        self.assertEqual(contact(dict(wall_running=None,grounded=True)),"unknown")
        self.assertEqual(contact(dict(wall_running=False,grounded=None)),"unknown")
        self.assertEqual(contact(dict(wall_running=True,grounded=False)),"wall")
        self.assertIsNone(summarize([json.loads(line(0))])["best_peak_similarity"])
