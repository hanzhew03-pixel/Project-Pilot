from unittest import TestCase
from tools.skill_chain import run


class Skills(TestCase):
    def test_seven_stages_from_rest(self):
        t=[]
        r=run("edge","isolated",1,1,44,24,0,t)
        self.assertEqual((r["outcome"],r["stage"],r["ticks"]),("complete",7,198))
        self.assertEqual([(s.tick,s.events) for a,s in t if s.events],[
            (33,("jump",)),(34,("wall_start",)),(44,("wall_jump","wall_end")),
            (68,("air_jump",)),(132,("land","slide_start")),(133,("slide_jump","jump")),
            (192,("land","slide_start"))])
        self.assertEqual(r["ticks"]-r["touchdown"],6)
        self.assertTrue(all(s.grounded for a,s in t[-7:]))
        self.assertEqual([s.tick for a,s in t if a.jump],[33,44,68,133])

    def test_speed_loss_and_missed_slide_are_distinct(self):
        a=run("public","city",-1,-1,35,24,0)
        b=run("public","city",-1,-1,52,12,0)
        self.assertEqual((a["outcome"],a["stage"]),("miss_slide",5))
        self.assertEqual((b["outcome"],b["stage"]),("stopped",7))
        self.assertGreater(b["zero"],0)

    def test_contact_alone_is_not_success(self):
        r=run("jump","city",-1,-1,60,24,6)
        self.assertEqual(r["outcome"],"thin_support")
        self.assertLess(r["support"],.5)
        self.assertGreater(r["support"],0)

    def test_steering_after_kick_only(self):
        a,b=[],[]
        case=("edge","city",-1,1,44,24,0)
        raw=run(*case,trace=a)
        fixed=run(*case,trace=b,drift=20,lag=6,period=3)
        self.assertEqual(raw["outcome"],"miss_slide")
        self.assertEqual(fixed["outcome"],"complete")
        self.assertEqual(a[:50],b[:50])
        self.assertEqual(b[50][0].right,1)
        self.assertEqual(b[67][1].events,("air_jump",))

    def test_opposite_faces(self):
        for side in (-1,1):
            t=[]
            r=run("public","city",side,1,44,24,0,t,drift=20,period=6)
            self.assertEqual(r["outcome"],"complete")
            self.assertEqual(t[44][0].right,-side)
            self.assertEqual(r["turns"],24)
            self.assertEqual(t[67][0].right,-side)
            self.assertEqual(t[68][0].right,0)

    def test_invalid(self):
        for d in (dict(drift=True),dict(period=0),dict(period=13),dict(lag=1),
                  dict(drift=-1),dict(drift=20,lag=31)):
            with self.assertRaises(ValueError):
                run("public","city",1,1,44,24,0,**d)
