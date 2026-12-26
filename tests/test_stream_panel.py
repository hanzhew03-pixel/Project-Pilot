import unittest
from itertools import islice
from tools.stream_panel import plan,stream,measure,scene,run,air_events
from tools.roof_channel import residual


class Streaming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=plan()

    def test_plan(self):
        self.assertEqual(len(set(self.plan)),2304)
        self.assertEqual(self.plan[1644],("single_jump_candidate",30,"spiral",True,107,"wide"))

    def test_stream(self):
        for k,v in (("short",3),("wide",10),("burst",12)):
            a=list(islice(stream(k,42),200))
            self.assertEqual(a,list(islice(stream(k,42),200)))
            self.assertNotEqual(a[:60],a[60:120])
            self.assertTrue(all(0<=x<=v for x in a))

    def test_bounds(self):
        for bad in [(),(61,),(-1,),(2.2,),(True,),(0,None)]:
            with self.assertRaises(ValueError):
                run(scene(),"steps",False,"public",10,0,"ideal",True,latency=iter(bad))

    def test_turn(self):
        self.assertEqual(residual(-179,179,6),1)
        self.assertEqual(residual(179,-179,6),1)
        self.assertEqual(residual(13,0,6),3)
        self.assertEqual(residual(130,0,6),6)
        self.assertEqual(residual(0,0,6),1)

    def test_expired_ground_intent(self):
        trace=[]
        rear=measure(42,self.plan[42],"rear",trace)
        self.assertEqual(rear["air"],1)
        self.assertEqual(air_events(trace),[dict(issued=1194,applied=1206,delay=12,
             grounded_at_issue=True,grounded_at_delivery=False)])
        rejected=measure(42,self.plan[42],"ground")
        self.assertEqual((rejected["air"],rejected["end"]),(0,"fall"))
        local=measure(42,self.plan[42],"local")
        self.assertEqual((local["air"],local["end"]),(0,"finish"))

    def test_known_falls(self):
        for i in (495,857,1644,1853):
            c=self.plan[i]
            self.assertEqual(measure(i,c,"rear")["end"],"fall")
            result=measure(i,c,"combined")
            self.assertEqual((result["air"],result["end"]),(0,"finish"))
