import unittest
from axis_pairs9 import pair_edges

def e(trial, kind, t, x=0, y=0):
    return {"trial": trial, "kind": kind, "t": t, "x": x, "y": y}

class PairEdgesTests(unittest.TestCase):
    def reject(self, rows):
        with self.assertRaises(ValueError):
            pair_edges(rows)
    def test_empty_and_non_list(self):
        self.assertEqual(pair_edges([]), [])
        for rows in (None, (), {}): self.reject(rows)
    def test_pairs_reversed_distance_and_immutability(self):
        rows = [e(0, "down", 3), e(0, "up", 1, 3, 4), e(0, "down", 5, 1, 2), e(0, "up", 6, 4, 6)]
        original = [dict(row) for row in rows]
        self.assertEqual(pair_edges(rows), [
            {"trial": 0, "elapsed": -2, "distance": 5.0, "reversed": True},
            {"trial": 0, "elapsed": 1, "distance": 5.0, "reversed": False}])
        self.assertEqual(rows, original)
    def test_bad_numbers(self):
        invalid = [[e(-1, "down", 0), e(-1, "up", 1)], [e(True, "down", 0), e(1, "up", 1)]]
        for field in ("t", "x", "y"):
            for value in (True, float("nan"), float("inf"), -float("inf"), 10 ** 1000):
                rows = [e(0, "down", 0), e(0, "up", 1)]
                rows[1][field] = value
                invalid.append(rows)
        for rows in invalid: self.reject(rows)
    def test_missing_keys_unknown_kind_and_non_dict(self):
        missing = e(0, "down", 0)
        del missing["y"]
        for row in (missing, e(0, "press", 0), e(0, True, 0), e(0, None, 0), 1): self.reject([row])
    def test_trial_regression_and_cross_trial(self):
        cases = ([e(1, "down", 0), e(1, "up", 1), e(0, "down", 2), e(0, "up", 3)],
                 [e(0, "down", 0), e(1, "up", 1)])
        for rows in cases: self.reject(rows)
    def test_missing_and_duplicate_edges(self):
        cases = ([e(0, "up", 1)], [e(0, "down", 0)], [e(0, "down", 0), e(0, "down", 1), e(0, "up", 2)],
                 [e(0, "down", 0), e(0, "up", 1), e(0, "up", 2)])
        for rows in cases: self.reject(rows)

if __name__ == "__main__": unittest.main()
