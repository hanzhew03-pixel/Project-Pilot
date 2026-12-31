import unittest
from collections import Counter
from types import SimpleNamespace
from endpoint21 import crossing,l
from plan21 import build


def frame(t,z,v,floor=False):
    return SimpleNamespace(t=t,pos=(0,0,z),vel=(0,0,v),grounded=floor,wall_normal=None)


class Endpoints(unittest.TestCase):
    def test_balance(self):
        c=Counter()
        for i in (1,2,3):
            for j in build(l,'dev21b'+str(i)):
                w=j['trials']['wall_run']
                c[w['wall_sign'],w['wall_hold_s'],w['launch_vel'][0]]+=1
                self.assertEqual(set(j['order']),{'wall_run','freefall'})
        self.assertEqual(len(c),18)
        self.assertEqual(set(c.values()),{2})

    def test_bracket(self):
        a=[frame(0,20,-10),frame(.1,16,-70)]
        self.assertAlmostEqual(crossing(a+[frame(.2,6,0,True)]),.2)
        self.assertIsNone(crossing(a+[frame(.2,5.99,0,True)]))
        self.assertIsNone(crossing(a))

    def test_contact(self):
        a=[frame(0,20,-10),frame(.1,16,-70),frame(.2,8,0,True)]
        self.assertTrue(.1<crossing(a)<.2)
        a[-1].pos=(1,0,8)
        self.assertIsNone(crossing(a))
        a[-1].pos=(0,0,8)
        a[1].wall_normal=(1,0,0)
        self.assertIsNone(crossing(a))


if __name__=='__main__':
    unittest.main()
