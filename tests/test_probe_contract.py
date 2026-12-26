import copy
import unittest
from tools.probe_diagnostics import analyze, aggregate

class Independent(unittest.TestCase):

    def test_combined_span(self):
        row = analyze(self.s, self.e)
        aggregate([dict(row, boot_delta_s=172798)])
        with self.assertRaises(ValueError):
            aggregate([dict(row, boot_delta_s=172799)])
        aggregate([dict(row, boot_delta_s=172799, intro_delta_s=-172799,
                        intro_bucket='negative')])

    def setUp(self):
        self.s = dict(reason='unknown_state', wait_wakes=1, formal_reads=0, saw_prematch=0, saw_playing=0, private='DO_NOT_PRINT')
        self.e = [('terminal', 42, None), ('intro', 49, None), ('intro', 43, None), ('boot', 42, None)]

    def test_row(self):
        orig = copy.deepcopy([self.s, self.e])
        row = analyze(self.s, self.e)
        self.assertEqual(row, dict(kind='early_unknown', reads=0, state_code=None, boot_delta_s=0, intro_delta_s=1, intro_bucket='positive'))
        self.assertEqual(row, analyze(self.s, self.e[::-1]))
        self.assertEqual([self.s, self.e], orig)

    def test_matrix(self):
        rows = []
        for reason, n, kind in [('unknown_state', 1, 'later_unknown'), ('complete', 201, 'has_reads'), ('empty', 0, 'other_empty'), ('unknown_state', 0, 'early_unknown')]:
            for t, bucket in [(0, 'negative'), (42, 'zero'), (172799, 'positive'), (None, 'missing')]:
                ev = self.e[:1] + ([('intro', t, None)] if t is not None else [])
                if reason == 'unknown_state':
                    ev.append(('state', 42, 0))
                r = analyze(dict(self.s, reason=reason, formal_reads=n), ev)
                self.assertEqual((r['kind'], r['intro_bucket']), (kind, bucket))
                rows.append(r)
        a = aggregate(rows)
        self.assertEqual((a['read_sum'], a['known_states'], a['total']), (808, 8, 16))
        self.assertEqual(list(a['kinds'].values()), [4] * 4)
        self.assertEqual(list(a['intro_buckets'].values()), [4] * 4)

    def test_reject(self):
        for key, bad in [('reason', 'abc\n'), ('reason', 'DO_NOT_PRINT'), ('wait_wakes', False), ('formal_reads', -1), ('saw_playing', 2), ('saw_prematch', True)]:
            with self.assertRaises(ValueError) as err:
                analyze(dict(self.s, **{key: bad}), self.e)
            self.assertNotIn('DO_NOT_PRINT', str(err.exception))
        for bad in [('intro', True, None), ('state', 43, 0), ('state', 1, 2 ** 31), ('terminal', 4, None), ('boot', 5, None), ([], 1, None), ('state', 0, False)]:
            with self.assertRaises(ValueError):
                analyze(self.s, self.e + [bad])

    def test_limit(self):
        ev = self.e[:1] + [('intro', 0, None)] * 4095
        analyze(self.s, ev)
        with self.assertRaises(ValueError):
            analyze(self.s, ev + ev[-1:])

    def test_aggregate(self):
        row = analyze(self.s, self.e)
        for k, v in [('reads', 1), ('intro_delta_s', 0), ('kind', []), ('state_code', True), ('intro_bucket', {}), ('extra', 1), ('boot_delta_s', -1), ('boot_delta_s', 172800)]:
            with self.assertRaises(ValueError):
                aggregate([dict(row, **{k: v})])
        self.assertEqual(aggregate([])['total'], 0)

    def test_window_vectors(self):
        base = analyze(self.s, self.e)
        vectors = [
            ('exact_positive_fit', 172798, 1, 'positive', True),
            ('exact_negative_fit', 0, -172799, 'negative', True),
            ('missing_boot_zero', None, 0, 'zero', True),
            ('missing_delta_fit', 172799, None, 'missing', True),
            ('both_missing', None, None, 'missing', True),
            ('positive_over_one', 172798, 2, 'positive', False),
            ('negative_over_one', 0, -172800, 'negative', False),
            ('negative_boot', -1, 0, 'zero', False),
            ('wrong_sign', 10, 1, 'negative', False),
            ('null_as_zero', 10, None, 'zero', False),
        ]
        for name, boot, delta, bucket, valid in vectors:
            with self.subTest(case=name):
                row = dict(base, boot_delta_s=boot, intro_delta_s=delta, intro_bucket=bucket)
                if valid:
                    self.assertEqual(aggregate([row])['total'], 1)
                else:
                    with self.assertRaises(ValueError):
                        aggregate([row])
