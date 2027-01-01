import unittest
from collections import Counter
from segment import (local, step, cfg, level, sub, math, velocity_count,
                     inferred, outside, here, json, boundary)


def read(name):
    return json.loads((here/name).read_bytes())


class Timing(unittest.TestCase):
    def test_phase_carry(self):
        for initial in (121., 44., -15.):
            v=initial
            state=None
            height=0.
            speed=243.
            for tick in range(1,11):
                _,z,speed,v,_,_,state=sub.wall_step_substep(
                    speed,v,380.,1/60,cfg,level=level,state=state)
                height+=z
                expected,dz=local(initial,tick/60)
                self.assertAlmostEqual(v,expected,places=9)
                self.assertAlmostEqual(height,dz,places=9)
                self.assertAlmostEqual(state.rem,(-12*tick%5)/720,places=10)

    def test_crossing(self):
        h=1/144
        self.assertAlmostEqual(step(120,h),step(120,h,boundary))
        self.assertLess(step(121,h,boundary),step(121,h))
        for v in (100,3,-10,200):
            self.assertAlmostEqual(step(v,h),step(v,h,boundary))
        v,z=local(121,h/2)
        self.assertAlmostEqual(z,(121+(v-121)/4)*h/2)
        self.assertAlmostEqual(v,step(121,h))

    def test_inverse(self):
        for a in (221,120,10,-35):
            for n in (1,12,16,21):
                v,_=local(a,n/144)
                self.assertEqual(velocity_count(a,v),n)
                dx=sub.wall_step_substep(200,a,380,n/144,cfg,level=level)[0]
                self.assertEqual(inferred(dx,200,380,cfg['wall_decay'])[1],n)
        for a,b in [(5,5),(10,-58),(0,math.nan)]:
            with self.assertRaises(ValueError):
                velocity_count(a,b)
        for dt in (0,-1,math.inf):
            with self.assertRaises(ValueError):
                local(1,dt)

    def test_envelope(self):
        self.assertEqual(outside(6,14,15),0)
        self.assertEqual(outside(6,13,14),0)
        self.assertEqual(outside(6,13,12),-1)
        self.assertEqual(outside(7,18,19),1)
        self.assertEqual(outside(5,12,12),0)
        self.assertEqual(outside(7,15,19),0)

    def test_segments(self):
        rows=read('segments.json')
        self.assertEqual(set(rows),set(read('boundary.json')))
        all_rows=[s for group in rows.values() for s in group]
        self.assertEqual(Counter(s['phase'] for s in all_rows),
                         dict(fast=1,cut=114,rise=188,apex=106,sink=160))
        late=[s for s in all_rows if s['phase'] in ('apex','sink')]
        self.assertEqual(sum(s['n']==s['m'] for s in late),241)
        self.assertTrue(all(abs(s['n']-s['m'])<=1 for s in late))
        self.assertEqual(sum(bool(outside(s['t'],s['n'],s['m'])) for s in late),138)
        self.assertTrue(all(s['distance']==s['boundary'] for s in late))

    def test_regression(self):
        rows=read('boundary.json')
        old=read('../calibration36/wall.json')
        self.assertEqual(len(rows),114)
        for k,(a,b) in rows.items():
            self.assertEqual(a,old[k][0])
            self.assertEqual(a[1:3],b[1:3])
        self.assertEqual({k for k,(a,b) in rows.items() if a[0]>=.9>b[0]},
                         {'dev21b1_s09','dev35b1_s03'})
        self.assertEqual({k for k,(a,b) in rows.items() if b[0]>=.9>a[0]},
                         {'dev20b2_s01','dev27b3_s06'})
        scores=read('../calibration37/scores.json')
        delta=read('ten.json')
        self.assertEqual(set(delta),{k for k,v in scores.items() if len(v)==10})
        for k,d in delta.items():
            self.assertLessEqual(set(d),{'wall_run','wall_kick'})
            scores[k].update(d)
            self.assertEqual(scores[k]['wall_run']['score'],round(rows[k][1][0],8))
        self.assertEqual(sum(not r['misses'] for k in delta for r in scores[k].values()),538)
        self.assertEqual(sum(all(not r['misses'] for r in scores[k].values()) for k in delta),52)

class Cadence(unittest.TestCase):
    def test_grid(self):
        from cadence import delay
        self.assertEqual(delay(50,20),0)
        self.assertAlmostEqual(delay(50.01,20),49.99)
        self.assertEqual(delay(170,10),delay(170,20))
        with self.assertRaises(ValueError):
            delay(-1,20)

    def test_duplicate(self):
        from cadence import inspect_frames,profile
        from types import SimpleNamespace
        def f(i,t):
            return SimpleNamespace(seq=i,t=i*.05,grounded=False,
                vel=(0,0,-60-600*t),pos=(0,0,200-60*t-300*t*t))
        raw=[f(0,0),f(1,0),f(2,.1)]
        repeat,pairs=inspect_frames(raw)
        self.assertEqual(repeat,1)
        self.assertEqual(profile({'one':pairs})['script'][0],10)
        self.assertEqual(profile({'one':pairs})['motion'][0],10)
        for invalid in (raw[:2],raw[::2],raw[::-1]):
            with self.assertRaises(ValueError):
                inspect_frames(invalid)

    def test_fall(self):
        from cadence import profile
        data=read('fall.json')
        self.assertEqual({k for k,v in data.items() if not v},{'dev21b2_s03'})
        self.assertEqual(profile(data)['pairs'],893)
        self.assertEqual(profile(data)['script'][0],9.315)
        pairs=[r for group in data.values() for r in group]
        self.assertTrue(all(abs(n-m)<.001 and abs(g-600)<.01 for t,n,m,g in pairs))
        self.assertEqual(sum(bool(outside(round(t),round(n),round(m))) for t,n,m,g in pairs),428)
