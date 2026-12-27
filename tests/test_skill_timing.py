from unittest import TestCase
from tools.skill_timing import timings,matrix


class Timing(TestCase):
    def test_new_cases(self):
        cases=list(timings())
        self.assertEqual(len(set(cases)),24)
        self.assertEqual(len(set(k for k,r,d in cases)),24)
        for k,r,d in cases:
            self.assertFalse(k in (35,44,52,60) and r in (12,24,36,48) and d in (0,3,6,12))

    def test_pairing(self):
        gen=matrix()
        rows=[next(gen) for _ in range(4)]
        for k in ("profile","scene","sign","side","kick","reset","delay"):
            self.assertEqual(len(set(row[k] for row in rows)),1)
        self.assertIsNone(rows[0]["drift"])
        self.assertEqual([r["lag"] for r in rows[1:]],[5,6,7])
        self.assertTrue(all(r["period"]==3 for r in rows[1:]))
