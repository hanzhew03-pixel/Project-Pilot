import unittest
from paired39 import decode, json, here, BASIC, l


class Paired(unittest.TestCase):
    def test_equal_timestamp(self):
        head='[SCRIPT SV] [info] '
        start=head+'PP_M90 T r t freefall start 0'
        end=head+'PP_M90 T r t freefall end 1'
        q=head+'PP39 Q r t {} 0.5 0 0 1 0 0 -1 0 0 0 0 0 0 0 0 0 0 0 3'
        _,probe=decode([start,q.format(1),q.format(2),end],'r')
        self.assertEqual(probe['r','t']['duplicates'],1)
        for bad in (q.format(3),q.format(2).replace('-1','-2'),q.format(2)[:-1]+'4'):
            with self.assertRaises(ValueError):
                decode([start,q.format(1),bad,end],'r')

    def test_development(self):
        rows=json.loads((here/'results.json').read_bytes())
        self.assertEqual(len(rows),9)
        for c,expected in [('F',[9,9,9,8]),('Q',[5,9,9,8])]:
            self.assertEqual([sum(not r[c]['scores'][s]['misses'] for r in rows.values())
                              for s in BASIC],expected)
            self.assertTrue(all(r[c]['repeated']==0 for r in rows.values()))
        errors=[abs(x) for r in rows.values() for x in r['Q']['acceleration']['errors']]
        self.assertEqual(len(errors),23)
        self.assertLess(max(errors),.018)
        for b,total,repeated in [('1',297,0),('2',439,52),('3',866,430)]:
            windows=[w for k,r in rows.items() if k.startswith('dev39b'+b)
                     for w in r['Q']['timing'].values()]
            self.assertEqual(len(windows),9)
            self.assertEqual(sum(w['duplicates'] for w in windows),repeated)
            self.assertEqual(sum(w['count'] for w in windows),total-repeated)
            self.assertTrue(all(min(w['ticks'])>0 for w in windows))
