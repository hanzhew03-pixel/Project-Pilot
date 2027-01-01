import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from contacts import classify, summary, HERE, json, ledger
from baseline import report
from vertical import compare


def read(name):
    return json.loads((HERE / (name+'.json')).read_bytes())


class Boundaries(unittest.TestCase):
    def test_sweep_priority(self):
        for t in (0,1/60):
            for grounded in (True,False):
                r=classify([(False,grounded,t,0,0)],60)
                self.assertEqual(r['source'],'sweep')
                self.assertEqual(r['ms'],round(t*1000,4))

    def test_probe_then_rest(self):
        r=classify([(False,False,None,2,1),(False,True,None,-5,0),
                    (True,True,None,0,0),(True,True,None,0,0)],60)
        self.assertEqual((r['source'],r['step'],r['later_hit']),('probe',2,False))

    def test_invalid(self):
        for steps in ([],[(True,True,None,0,0)],[(False,True,None,-5,0)],
                      [(False,False,None,5,0)],[(False,True,0.02,0,0)],
                      [(False,True,None,-1,0),(False,True,None,0,0)]):
            with self.assertRaises(ValueError):
                classify(steps,60)

    def test_held_only(self):
        def frame(i):
            return SimpleNamespace(t=i/60,pos=(0,0,i),wall_running=True,fwd=1)
        trace=[frame(i) for i in range(4)]
        frames=[frame(i) for i in range(4)]
        frames[2].fwd=0
        self.assertEqual(compare(frames,trace),[(1,0)])
        frames[1].t+=.001
        with self.assertRaises(ValueError):
            compare(frames,trace)

    def test_ledger(self):
        data=read('contacts')
        scores=read('scores')
        with redirect_stdout(io.StringIO()):
            counts=summary(data)
            totals=report(scores)
        self.assertEqual(counts,{():71,('wall_run',):4,('freefall',):1,('brake',):2})
        self.assertEqual(totals,dict(groups=54,joint=51,ten_misses=3,
                                     height_change=8,distance=1,stop_time=1))
        probes={k:r for k,r in data.items() if r['source']=='probe'}
        self.assertEqual({k:r['step'] for k,r in probes.items()},
                         {'dev23b2_s01':51,'dev35b1_s01':57})
        timing=ledger('timing.json')
        for k,r in probes.items():
            f=timing[k]['freefall']
            self.assertIsNone(f['sim_ms'])
            self.assertTrue(f['passed'] and f['bracket_ms'][0]<r['ms']<f['bracket_ms'][1])
            self.assertTrue(r['vz']<0 and r['next_vz']==r['next_dz']==0 and not r['later_hit'])
        vertical=read('vertical')
        self.assertEqual(set(vertical),set(scores))
        self.assertTrue(all(r['held'] for r in vertical.values()))
        self.assertTrue(all(len(r["held"])==len(r["segments"]) for r in vertical.values()))
        from collections import Counter
        self.assertEqual(Counter(s[0] for r in vertical.values() for s in r["segments"]),
                         dict(rise=303,apex=106,sink=160))
        failed=[r for k,r in vertical.items() if 'height_change' in scores[k]['wall_run']['misses']]
        self.assertEqual(sum(abs(r['held'][-1][1])>1 for r in failed),5)
        self.assertEqual(sum(r['held'][-1][1]*r['end']>0 for r in failed),7)
