import json,unittest
from pathlib import Path
import numpy as np
from test_geometry import world
from motion import Arena,CONFIG
import dynamics4


class Responses(unittest.TestCase):
    def setUp(self):
        self.e=Arena(world(),CONFIG,mode='off')
        self.e.reset([-100,0,0])
        self.e.vel[0]=260

    def test_released_jump_and_side(self):
        e=self.e
        e.step((1,0),sprint=True,jump=True)
        for _ in range(5):e.step((1,0))
        e.step((0,-1))
        self.assertEqual(e.events,('turn',))
        self.assertLess(e.vel[1],-154)
        prior=e.vel[:2].copy()
        e.step((0,-1))
        self.assertFalse(e.events)
        e.step((0,-1),jump=True)
        self.assertEqual(e.events,('double',))
        np.testing.assert_allclose(e.vel[:2],prior+180*(np.array([0,-1])-prior/np.linalg.norm(prior)))
        e.step((0,-1),jump=True)
        self.assertFalse(e.events)

    def test_same_step_precedence(self):
        e=self.e
        e.step((1,0),jump=True,sprint=True)
        e.step()
        e.step((0,1),jump=True)
        self.assertEqual(e.events,('double',))
        self.assertTrue(57<e.vel[0]<59 and 183<e.vel[1]<185)

    def test_air_gates(self):
        c=self.e.cfg
        for v,w,t,second in [([100.,0],[0,1],.1,False),([260.,0],[0,-1],.8,False),
                              ([260.,0],[0,0],.1,True),([260.,0],[0,1],None,True)]:
            v=np.array(v)
            result,event=dynamics4.air_velocity(v,np.array(w),c,t,second)
            np.testing.assert_allclose(result,v)
            self.assertIsNone(event)

    def test_entry_bounds(self):
        e=self.e
        for speed,trigger in [(199,False),(200,True),(201,True),(260,True),(261,False)]:
            e.reset([-100,0,0])
            e.vel[0]=speed
            e.step((1,0),crouch=True)
            self.assertEqual(e.in_slide,trigger)
            self.assertEqual('slide_boost' in e.events,trigger)
            if trigger:self.assertLess(e.vel[0],400)

    def test_no_retrigger_and_cancel(self):
        e=self.e
        e.step((1,0),crouch=True)
        e.step((1,0),crouch=True)
        self.assertFalse(e.events)
        e.step((1,0),sprint=True)
        self.assertEqual(e.events,('slide_cancel',))
        e.vel[0]=260
        e.step((1,0),crouch=True)
        self.assertEqual(e.events,('slide',))
        e.reload(CONFIG.with_name('config_before_air.json'))
        self.assertFalse(e.in_slide)
        self.assertFalse(e.recovery)

    def test_slide_exit_inside_step(self):
        for f in [False,True]:
            distance,v,done=dynamics4.slide_step(125.1,f,1/60,self.e.cfg)
            self.assertTrue(done and 0<distance<125.1/60)
            self.assertTrue(v==80 if f else 99<v<105)

    def test_invalid_models(self):
        for key,field,value in [('air_response','turn_curve',[[1,1,1],[1,2,2]]),
                                ('air_response','jump_drive',-1),('flat_slide','recovery',float('nan')),
                                ('flat_slide','exit',210),('flat_slide','cap',200)]:
            bad=json.loads(json.dumps(self.e.cfg))
            bad[key][field]=value
            with self.assertRaises(ValueError):dynamics4.validate(bad)
