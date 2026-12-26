import unittest
from tools.route_confirmation import plan,measure,summarize,replay,check


def as_csv(record):
    return {k:str(v) for k,v in record.items()}


class Confirmation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=plan()[:3]
        cls.rows=[as_csv(replay(i)) for i in range(3)]
        cls.ref=[as_csv(summarize(measure((i,"pivot" if abs(c[4])>=90 else "aligned"))))
                 for i,c in enumerate(cls.cases)]

    def test_equal(self):
        self.assertEqual(check(self.rows,self.ref,self.cases)["finish"],3)

    def test_no_substitution(self):
        for k,v in (("ticks","1"),("low_any","7"),("mode","aligned"),("offset","0")):
            with self.assertRaises(ValueError):
                check([{**self.rows[0],k:v},*self.rows[1:]],self.ref,self.cases)

    def test_missing(self):
        for ref in (self.ref[1:],self.ref+self.ref):
            with self.assertRaises(ValueError):
                check(self.rows,ref,self.cases)
        with self.assertRaises(ValueError):
            check(self.rows[1:],self.ref,self.cases)

    def test_repeated_turn(self):
        self.assertEqual(replay(1910)["ticks"],734)
        self.assertEqual(replay(479)["low_final"],0)
