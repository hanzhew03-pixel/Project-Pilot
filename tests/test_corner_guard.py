import unittest
from tools.corner_guard import guarded,Map,corners,trial,feelers,fixture,PUBLIC,replace


class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()
        cls.corner=next(corners(cls.scene))

    def test_reflections(self):
        for corner in list(corners(self.scene))[:4]:
            for duck in (False,True):
                for angle in (-10,0,10):
                    row=trial(self.scene,corner,duck=duck,angle=angle)
                    self.assertEqual(row["baseline"],0)
                    self.assertTrue(row["trigger"])
                    self.assertGreater(row["assisted"],180)

    def test_passive(self):
        for p in (dict(flat=True),dict(offset=.001),dict(offset=-.001)):
            row=trial(self.scene,self.corner,**p)
            self.assertFalse(row["trigger"])
            self.assertTrue(row["unchanged"])

    def test_invalid_targets(self):
        obs=dict(grounded=False,wall=False,velocity=(200,0,0),crouched=True)
        for rays in ((),((.5,0),(.5,0)),((.4,0),(.5,1))):
            self.assertFalse(guarded(obs,rays).d)
        for change in (dict(grounded=True),dict(wall=True),dict(velocity=(0,0,0)),dict(velocity=(30,40,0))):
            self.assertFalse(guarded({**obs,**change},((.5,0),(.5,1))).d)

    def test_no_probes(self):
        state=fixture(self.scene,(-1050,-1260,24),(0,0,0),PUBLIC).state
        self.assertEqual(feelers(state,self.scene.spatial),())
        self.assertEqual(feelers(replace(state,grounded=True,vel=(30,50,0)),self.scene.spatial),())
