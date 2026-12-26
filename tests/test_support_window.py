import unittest
from tools.support_window import measure,jobs,plan,scene,evaluate
from tools.support_report import describe,summarize,validate
from tools.support_audit import review


class Windows(unittest.TestCase):
    def test_full(self):
        hit=dict(tick=1,support=[1,.6,.49,.25,.95,1,1],reason=None,left=None)
        row=describe(hit,7)
        self.assertEqual(row["outcome"],"complete")
        self.assertEqual(row["under_half"],2)
        self.assertEqual(row["minimum"],.25)
        self.assertEqual(row["first_full"],0)

    def test_termination(self):
        hit=dict(tick=22,support=[.5],reason=None,left=None)
        row=describe(hit,22)
        self.assertEqual(row["outcome"],"censored")
        self.assertIsNone(row["final"])
        self.assertEqual(row["under_half"],0)

    def test_reject(self):
        hit=dict(tick=5,support=[.5]*7,reason=None,left=None)
        for changes in (dict(support=[]),dict(support=[1]*6),dict(support=[True]*7),
                        dict(support=[float("nan")]*7),dict(support=[0]*7),
                        dict(tick=0),dict(left=7,reason="jump"),dict(reason="edge"),
                        dict(support=[1],left=2,reason="edge")):
            with self.assertRaises(ValueError):
                describe({**hit,**changes},11)

    def test_edge_and_jump(self):
        for i,m,tick,left,reason in [(59,"baseline",1102,5,"edge"),(264,"aligned",90,5,"jump"),
                                     (427,"baseline",95,3,"jump")]:
            r=measure((i,m))
            hit=next(h for h in r["contacts"] if h["tick"]==tick)
            self.assertEqual((hit["left"],hit["reason"]),(left,reason))
            self.assertEqual(summarize(r)[reason],1)
            self.assertEqual(evaluate(scene(),plan()[i],i,m),r["result"])

    def test_low(self):
        risk=summarize(measure((479,"aligned")))
        self.assertEqual(risk["low_final"],1)
        self.assertEqual(risk["edge"],0)
        self.assertEqual(summarize(measure((479,"pivot")))["low_final"],0)

    def test_jobs(self):
        self.assertEqual(len(list(jobs(0,3840,("baseline","aligned","pivot")))),8640)
        with self.assertRaises(ValueError):
            validate([],["aligned"])

    def test_overlapping(self):
        r=measure((59,"baseline"))
        r["contacts"][1]["tick"]=r["contacts"][0]["tick"]+1
        with self.assertRaises(ValueError):
            summarize(r)

    def test_next_landing(self):
        row,=review(measure((59,"baseline")))
        self.assertEqual(row["gate_gains"],0)
        self.assertEqual((row["departure"],row["return_tick"]),(1107,1133))
        self.assertEqual(row["height_change"],-66)
        self.assertIsNone(row["first_full"])

    def test_beyond_window(self):
        row,=review(measure((479,"aligned")))
        self.assertEqual(row["window"],"complete")
        self.assertEqual(row["cause"],"jump")
        self.assertEqual(row["departure"]-row["tick"],8)

    def test_counter_mismatch(self):
        record=measure((59,"baseline"))
        record["result"]["skipped"]+=1
        with self.assertRaises(RuntimeError):
            review(record)
