import unittest
import json
from summarize18 import summarize, unique, g


def sample():
    def fields(skill):
        return dict(dict.fromkeys(g.REQUIRED[skill], 100), events=[g.REQUIRED_EVENT[skill]])
    return {f"m90v2_s{i:02d}": {k: dict(real=fields(k), sim=fields(k), direction=True)
                                for k in g.REQUIRED} for i in range(1, 47)}


class TestReport(unittest.TestCase):
    def test_threshold(self):
        x = sample()
        x['m90v2_s01']['brake']['sim']['stop_time'] = 90
        self.assertEqual(summarize(x)['joint'], 46)
        x['m90v2_s01']['brake']['sim']['stop_time'] = 89.99999
        y = summarize(x)
        self.assertEqual(y['joint'], 45)
        self.assertGreater(y['lower95'], .90)
        self.assertEqual(y['reasons'], {'brake.stop_time': 1})

    def test_missing_and_discrete(self):
        x = sample()
        x['m90v2_s01']['slide']['direction'] = False
        x['m90v2_s01']['jump']['sim']['events'].append('wall')
        x['m90v2_s02']['wall_kick'] = {'unverified': True}
        y = summarize(x)
        self.assertEqual(y['joint'], 44)
        self.assertLess(y['lower95'], .90)
        self.assertEqual(y['reasons'], {'event': 1, 'direction': 1})
        self.assertEqual(y['by_skill']['wall_kick'], [45, 1, None])

    def test_reject(self):
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=unique)
        x = sample()
        del x['m90v2_s02']['brake']
        with self.assertRaises(ValueError):
            summarize(x)
        del x['m90v2_s02']
        with self.assertRaises(ValueError):
            summarize(x)


if __name__ == '__main__':
    unittest.main()
