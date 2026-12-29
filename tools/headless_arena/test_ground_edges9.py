import unittest
from ground_edges9 import flat_check
from motion import load, brake_distance


class GroundCheck(unittest.TestCase):
    def setUp(self):
        self.cfg=load()
        self.rows=[dict(kind=k,trial=0,i=i,t=t,x=x,vx=v,f=f)
                   for k,i,t,x,v,f in [('down',1,0,0,18,.5),('down',1,0,.2592,36,1),('up',4,.65,155,249,0)]]

    def test_equal_timestamps(self):
        d=flat_check(self.rows,brake_distance(249,1,self.cfg),self.cfg)
        self.assertAlmostEqual(d['start_accel'],2500)
        self.assertAlmostEqual(d['remaining_error'],0)

    def test_invalid(self):
        for key,value in [('trial',1),('i',2),('t',.025),('f',.5),('vx',0),('x',2),('x',float('nan'))]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                flat_check([self.rows[0],dict(self.rows[1],**{key:value}),self.rows[2]],20,self.cfg)
        with self.assertRaises(ValueError):
            flat_check(self.rows[1:],20,self.cfg)


    def test_axis_pair_across_script_ticks(self):
        from ground_edges9 import same_rise
        p,q=[dict(r,vy=0,y=0) for r in self.rows[:2]]
        q['t']=1/30
        self.assertTrue(same_rise(p,q))
        for key,val in [('kind','up'),('i',2),('trial',1),('x',.52),('vx',37),('y',.01),('t',.05),('f',.5)]:
            with self.subTest(key=key):
                self.assertFalse(same_rise(p,dict(q,**{key:val})))
