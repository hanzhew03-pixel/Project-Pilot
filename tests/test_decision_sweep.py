import unittest
from math import cos,sin,radians
from tools.decision_sweep import Map,run,choose,SUPPORTED_HZ


class DecisionSweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()

    def test_unsaturated_rotation(self):
        for hz in SUPPORTED_HZ:
            stride=60//hz
            for a in (-5,0,5):
                obs={"goal":(cos(radians(a)),sin(radians(a)),0),
                     "grounded":True,"floor":0}
                self.assertAlmostEqual(6*stride*choose(obs,stride,True).yaw,a)

    def test_rollout_saturation(self):
        for a in (-90,90):
            obs={"goal":(0,a,0),"grounded":True,"floor":100}
            for hz in SUPPORTED_HZ:
                keys=choose(obs,60//hz,True)
                self.assertEqual(keys.yaw,a/90)
                self.assertFalse(keys.jump)

    def test_reference_twenty(self):
        for rev in (False,True):
            baseline=self.scene.play("steps",rev)
            for adaptive in (False,True):
                r=run(self.scene,"steps",rev,20,0,adaptive)
                self.assertEqual((baseline.end,baseline.tick),(r["end"],r["ticks"]))
                self.assertEqual(r["gates"],6)

    def test_ten_hz_failure_and_recovery(self):
        a=run(self.scene,"switchback",False,10,0,False)
        self.assertEqual((a["end"],a["gates"]),("fall",2))
        for phase in (0,5):
            b=run(self.scene,"switchback",False,10,phase,True)
            self.assertEqual((b["end"],b["gates"]),("finish",15))
            self.assertEqual(b["landings"],b["jumps"])

    def test_phase_is_idle_prefix(self):
        a=run(self.scene,"steps",False,10,0,True)
        b=run(self.scene,"steps",False,10,5,True)
        self.assertEqual(b,dict(a,ticks=a["ticks"]+5))

    def test_reject_timing(self):
        for hz,phase in ((7,0),(10,6),(20,-1),(60,True)):
            with self.assertRaises((ValueError,TypeError)):
                run(self.scene,"steps",False,hz,phase,True)
