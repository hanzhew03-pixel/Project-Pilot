from itertools import pairwise, permutations
from math import dist
import unittest

from tools.route_course import draw_orders, evaluate

# 原创合成点，水平跨度 100，与实机坐标无关。
POINTS = {k: (x, 0, i*5) for i, (k, x) in enumerate(zip("ABCDEF", (0, 12, 24, 78, 89, 100)))}
LINKS = set(permutations(POINTS, 2))


class RouteTests(unittest.TestCase):
    def test_mixed_distances_and_unique_orders(self):
        selections = set()
        for n in (4, 5):
            for seed in range(100):
                orders = draw_orders(POINTS, LINKS, POINTS, seed=seed, span=100, count=n)
                self.assertGreaterEqual(len(orders), 2)
                self.assertEqual(len(orders), len(set(orders)))
                selections.add(frozenset(orders[0]))
                for route in orders:
                    self.assertEqual(len(set(route)), n)
                    self.assertEqual(set(route), set(orders[0]))
                    legs = [dist(POINTS[a][:2], POINTS[b][:2]) for a,b in pairwise(route)]
                    self.assertLessEqual(min(legs), 30)
                    self.assertGreaterEqual(max(legs), 70)
        self.assertGreater(len(selections), 2)

    def test_seed_and_directed_access(self):
        links = LINKS - {("B", "F"), ("C", "D"), ("D", "B")}
        a = draw_orders(POINTS, links, ["B"], seed=28, span=100)
        b = draw_orders(dict(reversed(list(POINTS.items()))), links, ["B"], seed=28, span=100)
        self.assertEqual(a, b)
        for route in a:
            self.assertEqual(route[0], "B")
            self.assertTrue(set(pairwise(route)) <= links)

    def test_no_local_or_unreachable_fallback(self):
        for links, span in [(LINKS, 200), (set(), 100), (set(pairwise("ABEF")), 100)]:
            with self.assertRaises(ValueError):
                draw_orders(POINTS, links, POINTS, count=4, seed=0, span=span)

    def test_auto_can_use_four_if_five_unreachable(self):
        links = set(permutations("ABEF", 2))
        orders = draw_orders(POINTS, links, POINTS, seed=0, span=100)
        self.assertEqual(set(orders[0]), set("ABEF"))
        with self.assertRaises(ValueError):
            draw_orders(POINTS, links, POINTS, seed=0, span=100, count=5)
        with self.assertRaises(ValueError):
            draw_orders(POINTS | {"G": POINTS["A"]}, LINKS, POINTS, seed=0, span=100)

    def test_loop_and_early_visit_do_not_score(self):
        events = [(1, "D"), (2, "A"), (3, "C")] + [(i, "A") for i in range(4, 104)]
        score = evaluate("ABCD", events, limit_s=150)
        self.assertEqual((score.progress, score.outcome, score.charged_s), (.25, "timeout", 150))
        self.assertEqual(evaluate("ABCD", events + [(104, "B")], limit_s=150).completed, 2)

    def test_order_changes_result_and_splits(self):
        visits = list(enumerate("AABDCDE", 1))
        result = evaluate("ABCDE", visits, limit_s=7)
        self.assertEqual(result.splits_s, (1, 3, 5, 6, 7))
        self.assertEqual((result.progress, result.outcome), (1., "finish"))
        self.assertLess(evaluate("CABDE", visits, limit_s=7).progress, 1)
        self.assertEqual(evaluate("ABCDE", visits, limit_s=6).completed, 4)

    def test_interruption_and_invalid_inputs(self):
        for cause in ("death", "reset"):
            result = evaluate("ABCD", [(1, "A")], limit_s=20, end=cause)
            self.assertEqual((result.outcome, result.charged_s), (cause, 20))
        for order, events in [("ABCA", []), ("ABCD", [(0, "A")]),
                              ("ABCD", [(2, "A"), (2, "B")]), ("ABCD", [(float("nan"), "B")])]:
            with self.assertRaises(ValueError):
                evaluate(order, events, limit_s=20)


if __name__ == "__main__":
    unittest.main()
