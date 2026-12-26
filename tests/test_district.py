import unittest

from tools.district import PROFILES, ROUTES, build, center, graph, race
from tools.district_view import replay
from tools.parkour import Keys


class DistrictTests(unittest.TestCase):
    def test_graph(self):
        for p in PROFILES.values():
            links = graph(p)
            self.assertEqual(len(links),48)
            self.assertEqual(links,{(b,a) for a,b in links})
            self.assertFalse(graph(p,speed=0))
            self.assertFalse(graph(p,margin=200))
            self.assertNotIn((3,4),links)

    def test_geometry(self):
        for route in ROUTES.values():
            trial = build(route, PROFILES["public"])
            self.assertEqual(len(trial.course.boxes),16)
            self.assertEqual(trial.course.spawn,center(route[0]))
            self.assertEqual(len(trial.landings),len(route)-1)
            for i,(lo,hi) in enumerate(trial.course.boxes):
                x,y,z = center(i)
                self.assertTrue(lo[0]<x<hi[0] and lo[1]<y<hi[1] and z==hi[2])

    def test_bad_route(self):
        for r in [(0,1,2,3,4),(0,1,2,3,2),(0,1,2,3),
                  (True,2,3,7,11),(0,1,2,3,16)]:
            with self.assertRaises(ValueError):
                build(r,PROFILES["public"])

    def test_no_jump_falls(self):
        r = race("spiral",policy=lambda obs:Keys(w=True))
        self.assertEqual((r["end"],r["gates"]),("fall",0))

    def test_replay_matches_three_tick_execution(self):
        for rev in (False,True):
            r = race("steps","single_jump_candidate",rev,record=True)
            v = replay("steps","single_jump_candidate",rev)
            self.assertEqual(r["end"],"finish")
            self.assertEqual(v["end"],r["end"])
            self.assertEqual(len(v["frames"]),r["ticks"]+1)
            for _,tick,_,_,_,gates,pos,_ in r["trace"]:
                frame = v["frames"][tick]
                self.assertEqual(tuple(frame[:3]),pos)
                self.assertEqual(frame[5],gates)
            self.assertEqual(v["frames"][-1][5:7],[6,1])
