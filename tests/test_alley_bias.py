from unittest import TestCase
from tools.alley_bias import link,matrix


class Bias(TestCase):
    def test_exact_reference(self):
        row=next(matrix())
        base=link("public",52,0,0,"long",6)
        self.assertEqual({k:row[k] for k in base},base)
        self.assertTrue(row["buffered"])

    def test_truth_before_first_decision(self):
        a,b=[],[]
        ref=link("public",52,3,3,"long",12,a)
        shifted=link("public",52,3,3,"long",12,b,bias_y=-4,bias_v=-8)
        self.assertEqual(a[0],b[0])
        self.assertTrue(ref["passed"])
        self.assertFalse(shifted["passed"])
        self.assertEqual(shifted["loss"],294)
        self.assertEqual(shifted["x"],165)
        self.assertEqual(shifted["y"],b[-1][1].pos[1])
        self.assertIsNone(shifted["gate"])

    def test_faster_update_recovers(self):
        row=link("public",52,3,3,"long",6,bias_y=-4,bias_v=-8)
        self.assertTrue(row["passed"])
        self.assertGreater(row["gap"],8)

    def test_bad_offsets(self):
        for value in (float("nan"),float("inf"),True,None,101,-101):
            for key in ("bias_y","bias_v"):
                with self.assertRaises(ValueError):
                    link("public",52,0,**{key:value})
