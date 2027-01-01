"""Window tolerance and reconstructed sprint start at six-decimal precision."""
import unittest
from dataclasses import replace
import live_gate_runner11 as runner


class TraceStart(unittest.TestCase):
    def test_log_precision(self):
        f=runner.M90Frame(1,52.266670,(0.,0.,0.),(0.,0.,0.),0.,0.,0.,0.,
                          True,False,False,0,False,False,False)
        start=52.283337-1/60
        later=replace(f,seq=2,t=start+.05)
        event=runner.M90Event('axis',f.t,f.pos,f.vel,1.,0.)
        def build(first,events):
            return runner._build_real_samples_with_events(
                [first,later],events,t_start=start,t_end=start+.1,include_event_kinds=('axis',))
        self.assertEqual(build(f,[])[0].t,0.)
        early=replace(f,t=start-.000002)
        self.assertEqual(build(early,[event])[0].t,0.)
        self.assertAlmostEqual(build(early,[replace(event,t=early.t)])[0].t,.05)
        self.assertAlmostEqual(build(replace(f,t=start+.000003),[])[0].t,.000003)
