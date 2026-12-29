from sweep10 import separation
import unittest


class TestSeparation(unittest.TestCase):
    def test_unordered(self):
        self.assertEqual(separation([(4,True),(1,False),(3,True),(2,False)]),(2,3))

    def test_ambiguous(self):
        for rows in ([],[(0,False)],[(0,True)],[(1,True),(1,False)],[(0,True),(1,False)]):
            with self.assertRaises(ValueError):
                separation(rows)

    def test_malformed(self):
        for pair in ((-1,False),(False,False),(1,0),(float('nan'),True),(float('inf'),True)):
            with self.assertRaises(ValueError):
                separation([(0,False),(2,True),pair])


    def test_decel(self):
        from sweep10 import effective_decel
        # With 10 units/s lost per tick, the observed speeds are 30, 20, 10.
        self.assertEqual(effective_decel(40,10,6,10),100)
        self.assertEqual(effective_decel(40,0,6,10),100)
        for args in [(40,50,1,10),(40,0,0,10),(40,0,6,0),(True,0,1,10),(40,0,float('nan'),10)]:
            with self.assertRaises(ValueError):
                effective_decel(*args)
