import unittest
from tools.roof_challenge import Map,cases,delays,evaluate,run
from tools.roof_channel import request,pivot_if_stopped


class Challenge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene=Map()
        cls.plan=cases(cls.scene)

    def test_plan(self):
        self.assertEqual(len(self.plan),3840)
        self.assertEqual(len(set(self.plan)),3840)
        self.assertEqual(self.plan[1033],("legacy",10,"steps",False,135,"burst"))
        self.assertEqual(self.plan,cases(self.scene))

    def test_delays(self):
        self.assertEqual(delays("variable",0),delays("variable",0))
        self.assertNotEqual(delays("variable",1),delays("variable",0))
        for seq in ((),(True,),(1.5,),(-1,),(61,),(3,)*61):
            with self.assertRaises(ValueError):
                run(self.scene,"market",False,"public",10,0,seq,True)

    def test_strafe_direction(self):
        for velocity,expected in [((0,0),True),((250,0),True),((200,110),True),
                                  ((200,-120),False),((-200,0),False),((0,200),False)]:
            obs=dict(grounded=True,floor=50,velocity=(*velocity,0),goal=(5,0,0))
            self.assertTrue(request(obs,10,False).jump)
            self.assertEqual(request(obs,10,False,True).jump,expected)
            obs["grounded"]=False
            self.assertFalse(request(obs,10,True,True).jump)

    def test_large_offset(self):
        for profile in ("legacy","public","single_jump_candidate"):
            case=(profile,10,"steps",False,135,"burst")
            i=self.plan.index(case)
            for mode,outcome in (("baseline","finish"),("candidate","fall"),("aligned","finish")):
                result=evaluate(self.scene,case,i,mode)
                self.assertEqual(result["end"],outcome)
                self.assertEqual(result["air_jump"],0)

    def test_timing(self):
        for align,t in ((False,36),(True,42)):
            trace=[]
            run(self.scene,"steps",False,"legacy",10,135,delays("burst",1033),
                True,trace,retain=True,align=align)
            self.assertEqual(next(row["t"] for row in trace if "jump" in row["events"]),t)

    def test_airborne_delivery(self):
        orig=evaluate(self.scene,self.plan[12],12,"baseline",audit=True)
        self.assertEqual(orig["air_events"][0],dict(issued=1677,applied=1683,delay=6,
                         grounded_at_issue=True,grounded_at_delivery=False))
        self.assertEqual(len(orig["air_events"]),orig["air_jump"])
        new=evaluate(self.scene,self.plan[12],12,"aligned",audit=True)
        self.assertEqual(new["air_events"],[])

    def test_pivot_stopped_only(self):
        obs=dict(goal=(0,10,0),grounded=True,floor=40,speed=0)
        keys=request(obs,10,False)
        self.assertTrue(keys.d)
        pivot=pivot_if_stopped(obs,keys)
        self.assertFalse(pivot.d)
        self.assertEqual(pivot.yaw,keys.yaw)
        for change in (dict(grounded=False),dict(speed=.01),dict(goal=(1,0,0))):
            self.assertEqual(pivot_if_stopped({**obs,**change},keys),keys)

    def test_pivot_recovery(self):
        case=self.plan[1910]
        self.assertEqual(case,("single_jump_candidate",30,"steps",False,135,"variable"))
        self.assertEqual(evaluate(self.scene,case,1910,"aligned")["end"],"fall")
        result=evaluate(self.scene,case,1910,"pivot")
        self.assertEqual(result["end"],"finish")
        self.assertEqual(result["air_jump"],0)
