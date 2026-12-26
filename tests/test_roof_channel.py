import unittest
from tools.parkour import Keys
from tools.roof_channel import Map,corrected,request,run


class RoofChannel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()

    def test_shortest_angle(self):
        keys=Keys(w=True,jump=True)
        self.assertEqual(corrected(keys,-171,171,6),Keys(w=True,jump=True,yaw=.5))
        self.assertEqual(corrected(keys,171,-171,6).yaw,-.5)
        self.assertEqual(corrected(keys,530,170,3).yaw,0.)
        self.assertEqual(corrected(keys,960,0,3).yaw,-1.)

    def test_retain(self):
        obs=dict(goal=(1,0,0),grounded=True,floor=0)
        self.assertFalse(request(obs,10,False).jump)
        self.assertTrue(request(obs,10,True).jump)
        for change in (dict(grounded=False),dict(goal=(1,1,0)),dict(goal=(-1,0,0))):
            self.assertFalse(request({**obs,**change},10,True).jump)

    def test_missed_request(self):
        for retry in (False,True):
            trace=[]
            result=run(self.scene,"steps",False,"public",10,0,"late",True,trace,retain=retry)
            self.assertEqual(result["end"],"finish" if retry else "fall")
            self.assertEqual(result["issued"],result["skipped"]+result["pending"]+result["applied"])
            times=[r["last"] for r in trace]
            self.assertEqual(times,sorted(times))
            self.assertNotIn(390,times)
            self.assertGreater(next(r for r in trace if r["t"]==390)["floor"],18)
            self.assertEqual("jump" in next(r for r in trace if r["t"]==396)["events"],retry)
            self.assertFalse(any("air_jump" in r["events"] for r in trace))

    def test_latency(self):
        for name,offset in (("steps",45),("market",0)):
            for c in (False,True):
                result=run(self.scene,name,True,"public",20,offset,"fixed",c,retain=c)
                self.assertEqual(result["end"],"finish" if c else "fall")

    def test_ideal(self):
        for hz in (10,20):
            original=self.scene.play("steps",False,hz=hz)
            for c in (False,True):
                result=run(self.scene,"steps",False,"public",hz,0,"ideal",c,retain=c)
                self.assertEqual((result["end"],result["ticks"]),(original.end,original.tick))
                self.assertEqual(result["skipped"],0)

    def test_invalid(self):
        for h,o in ((11,0),(0,0),(10,181),(20,True)):
            with self.assertRaises(ValueError):
                run(self.scene,"steps",False,"public",h,o,"ideal",False)
