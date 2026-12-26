'''Unit tests for offline probe batch summaries.'''

import copy
import unittest

from tools.probe_batch import summarize
from tools.probe_diagnostics import aggregate


def _row(
    kind='early_unknown',
    reads=0,
    state_code=None,
    boot_delta_s=None,
    intro_delta_s=None,
    intro_bucket='missing',
):
    return {
        'kind': kind,
        'reads': reads,
        'state_code': state_code,
        'boot_delta_s': boot_delta_s,
        'intro_delta_s': intro_delta_s,
        'intro_bucket': intro_bucket,
    }


class ProbeBatchTests(unittest.TestCase):
    def test_normal_summary(self):
        rows = [
            _row(),
            _row(
                state_code=0,
                boot_delta_s=0,
                intro_delta_s=0,
                intro_bucket='zero',
            ),
            _row(
                kind='later_unknown',
                reads=2,
                state_code=-7,
                boot_delta_s=1,
                intro_delta_s=-2,
                intro_bucket='negative',
            ),
            _row(
                kind='later_unknown',
                state_code=7,
                boot_delta_s=2,
                intro_delta_s=3,
                intro_bucket='positive',
            ),
            _row(
                kind='has_reads',
                reads=5,
                boot_delta_s=3,
            ),
            _row(kind='other_empty'),
        ]

        result = summarize(rows)

        self.assertEqual(
            set(result),
            {
                'counts',
                'early_unknown_count',
                'early_unknown_missing_state',
                'boot_bins',
                'state_histogram',
                'read_rows',
            },
        )
        self.assertEqual(result['counts'], aggregate(rows))
        self.assertEqual(result['counts']['total'], 6)
        self.assertEqual(result['counts']['read_sum'], 7)
        self.assertEqual(
            result['counts']['kinds'],
            {
                'early_unknown': 2,
                'later_unknown': 2,
                'has_reads': 1,
                'other_empty': 1,
            },
        )
        self.assertEqual(
            result['counts']['intro_buckets'],
            {
                'missing': 3,
                'negative': 1,
                'zero': 1,
                'positive': 1,
            },
        )
        self.assertEqual(result['early_unknown_count'], 2)
        self.assertEqual(result['early_unknown_missing_state'], 1)
        self.assertEqual(
            result['boot_bins'],
            {'missing': 2, 'zero': 1, 'one': 1, 'many': 2},
        )
        self.assertEqual(result['state_histogram'], {'-7': 1, '0': 1, '7': 1})
        self.assertEqual(list(result['state_histogram']), ['-7', '0', '7'])
        self.assertEqual(result['read_rows'], 2)

    def test_empty_list(self):
        result = summarize([])

        self.assertEqual(
            result,
            {
                'counts': aggregate([]),
                'early_unknown_count': 0,
                'early_unknown_missing_state': 0,
                'boot_bins': {'missing': 0, 'zero': 0, 'one': 0, 'many': 0},
                'state_histogram': {},
                'read_rows': 0,
            },
        )
        self.assertEqual(result['counts']['total'], 0)
        self.assertEqual(result['counts']['read_sum'], 0)

    def test_missing_values_and_zero_codes(self):
        rows = [
            _row(),
            _row(
                state_code=0,
                boot_delta_s=0,
                intro_delta_s=0,
                intro_bucket='zero',
            ),
            _row(kind='later_unknown'),
            _row(kind='other_empty'),
        ]

        result = summarize(rows)

        self.assertEqual(result['counts'], aggregate(rows))
        self.assertEqual(result['early_unknown_count'], 2)
        self.assertEqual(result['early_unknown_missing_state'], 1)
        self.assertEqual(
            result['boot_bins'],
            {'missing': 3, 'zero': 1, 'one': 0, 'many': 0},
        )
        self.assertEqual(result['state_histogram'], {'0': 1})
        self.assertIn('0', result['state_histogram'])
        self.assertEqual(result['read_rows'], 0)

    def test_invalid_rows_are_rejected(self):
        invalid_rows = {
            'missing key': [
                {key: value for key, value in _row().items() if key != 'state_code'}
            ],
            'extra key': [{**_row(), 'unexpected': 1}],
            'boolean reads': [_row(reads=True)],
            'negative reads': [_row(reads=-1)],
            'early_unknown with reads': [_row(reads=1)],
            'other_empty with reads': [_row(kind='other_empty', reads=1)],
            'has_reads without reads': [_row(kind='has_reads')],
            'state code on has_reads': [
                _row(kind='has_reads', reads=2, state_code=1)
            ],
            'state code on other_empty': [
                _row(kind='other_empty', state_code=0)
            ],
            'boolean state code': [_row(state_code=True)],
            'state code too small': [_row(state_code=-2147483649)],
            'state code too large': [_row(state_code=2147483648)],
            'boolean boot delta': [_row(boot_delta_s=False)],
            'negative boot delta': [_row(boot_delta_s=-1)],
            'boot delta too large': [_row(boot_delta_s=172800)],
            'boolean intro delta': [_row(intro_delta_s=False)],
            'intro delta too small': [_row(intro_delta_s=-172800)],
            'intro delta too large': [
                _row(intro_delta_s=172800, intro_bucket='positive')
            ],
            'incorrect intro bucket': [
                _row(intro_delta_s=1, intro_bucket='negative')
            ],
            'delta sum too large': [
                _row(
                    boot_delta_s=172799,
                    intro_delta_s=1,
                    intro_bucket='positive',
                )
            ],
        }

        for name, bad_rows in invalid_rows.items():
            with self.subTest(case=name):
                with self.assertRaises(Exception) as expected:
                    aggregate(bad_rows)
                with self.assertRaises(type(expected.exception)):
                    summarize(bad_rows)

        with self.assertRaises(Exception) as expected:
            aggregate(None)
        with self.assertRaises(type(expected.exception)):
            summarize(None)

    def test_input_is_not_modified(self):
        rows = [
            _row(
                state_code=-2147483648,
                boot_delta_s=172799,
                intro_delta_s=0,
                intro_bucket='zero',
            ),
            _row(
                kind='later_unknown',
                state_code=2147483647,
                boot_delta_s=0,
                intro_delta_s=172799,
                intro_bucket='positive',
            ),
        ]
        original = copy.deepcopy(rows)

        result = summarize(rows)

        self.assertEqual(rows, original)
        self.assertEqual(
            result['state_histogram'],
            {'-2147483648': 1, '2147483647': 1},
        )
        self.assertEqual(
            result['boot_bins'],
            {'missing': 0, 'zero': 1, 'one': 0, 'many': 1},
        )
        self.assertEqual(result['early_unknown_count'], 1)
        self.assertEqual(result['early_unknown_missing_state'], 0)
        self.assertEqual(result['read_rows'], 0)


if __name__ == '__main__':
    unittest.main()
