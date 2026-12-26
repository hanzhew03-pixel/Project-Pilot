import unittest
from math import dist
from tools.spawn_offset import shifted,scenarios,scene,trial,coverage


class SpawnOffset(unittest.TestCase):
    def test_geometry(self):
        city=scene()
        for name in city.data["routes"]:
            for reverse in (False,True):
                base=city.runner(name,reverse)[0].env
                original=base.course.spawn
                target=base.trial.targets[0][1]
                for delta in (-36,-12,12,36):
                    changed=shifted(base,delta)
                    point=changed.course.spawn
                    self.assertEqual(original,base.course.spawn)
                    self.assertEqual(changed.targets,base.trial.targets)
                    self.assertAlmostEqual(dist(original,point),abs(delta))
                    self.assertAlmostEqual(coverage(point,base.course.boxes),1)
                    self.assertAlmostEqual(sum((x-y)*(z-y) for x,y,z in zip(point,original,target)),0.)

    def test_reject(self):
        base=scene().runner("steps")[0].env
        for bad in (-49,49,1.5,True):
            with self.assertRaises(ValueError):
                shifted(base,bad)

    def test_reproducible(self):
        cases=scenarios()
        self.assertEqual(cases,scenarios())
        self.assertEqual(len(set(cases)),960)
        self.assertEqual(trial((0,cases[0])),trial((0,cases[0])))
