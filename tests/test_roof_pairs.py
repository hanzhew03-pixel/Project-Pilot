import unittest
import io
from tools.roof_pairs import MODES,METRICS,pairs,report


class RoofPairs(unittest.TestCase):
    def setUp(self):
        self.case=("legacy",10,"steps",False,135,"burst")
        self.sources=[]
        for mode in MODES:
            r=dict.fromkeys(METRICS,0)
            r.update(ticks=99,issued=17,applied=16,pending=1,
                     end="fall" if mode=="candidate" else "finish")
            self.sources.append([dict(index=0,case=list(self.case),mode=mode,result=r)])

    def test_report(self):
        out=io.StringIO()
        self.assertEqual(report(pairs([self.case],self.sources),out),{("finish","fall","finish"):1})
        self.assertEqual(len(out.getvalue().splitlines()),2)

    def test_alignment(self):
        for diff in (dict(index=1),dict(index=False),dict(mode="aligned"),
                     dict(case=["legacy",10,"steps",0,135,"burst"])):
            with self.assertRaises(ValueError):
                list(pairs([self.case],[[{**self.sources[0][0],**diff}],*self.sources[1:]]))

    def test_missing_or_extra(self):
        for streams in (self.sources[:-1],[[],*self.sources[1:]],
                        [self.sources[0]+[False],*self.sources[1:]]):
            with self.assertRaises(ValueError):
                list(pairs([self.case],streams))

    def test_corrupt(self):
        item=self.sources[2][0]
        for d in (dict(pending=0),dict(land=-1),dict(ticks=0),dict(air_jump=False),dict(end="ok")):
            row={**item,"result":{**item["result"],**d}}
            with self.assertRaises(ValueError):
                list(pairs([self.case],[*self.sources[:2],[row]]))
