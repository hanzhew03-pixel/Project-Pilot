import unittest
from audit import here,json,gap


class Results(unittest.TestCase):
    def test_gap(self):
        self.assertEqual([gap(1,2,t) for t in [0,1,1.5,2,3]],[-1,0,0,0,1])
        for bad in [(0,0,1),(-1,2,1),(0,1,float('nan'))]:
            with self.assertRaises(ValueError):
                gap(*bad)

    def test_timing_coverage(self):
        d=json.loads((here/'timing.json').read_bytes())
        self.assertEqual(len(d),114)
        for action,n,passed,missing,outside in [('sprint',78,78,0,0),('brake',78,76,0,4),('freefall',113,108,2,12)]:
            rows=[r[action] for r in d.values() if 'score' in r.get(action,{})]
            self.assertEqual((len(rows),sum(v['passed'] for v in rows),
                              sum(v['sim_ms'] is None for v in rows),
                              sum(bool(v['gap_ms']) for v in rows)),(n,passed,missing,outside))
            for v in rows:
                if v['sim_ms'] is not None:
                    self.assertAlmostEqual(gap(*v['bracket_ms'],v['sim_ms']),v['gap_ms'],delta=.0002)
        self.assertTrue(d['dev21b2_s03']['freefall']['unverified'])

    def test_wall_ledger(self):
        w=json.loads((here/'wall.json').read_bytes())
        self.assertEqual(set(w),set(json.loads((here/'timing.json').read_bytes())))
        ref=json.loads((here.parent/'calibration35/live.json').read_bytes())
        for k,(a,b,c) in w.items():
            self.assertEqual(a[0]>=.9,c[0]>=.9)
            self.assertAlmostEqual(b[1],c[1])
            self.assertAlmostEqual(a[3],c[3])
            self.assertAlmostEqual(a[4],c[4])
            if k in ref:
                for v,key in [(a,'score'),(b,'candidate')]:
                    self.assertAlmostEqual(v[0],ref[k]['wall_run'][key],delta=1e-7)
        self.assertEqual([k for k,(a,b,c) in w.items() if a[0]>=.9>b[0]],['dev35b1_s03'])
