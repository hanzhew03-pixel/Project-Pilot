'''Independent, synthetic cross-validation for tools.probe_batch.summarize.

All expected summaries are literal hand calculations. No test uses the
implementation to derive an expected value, writes a file, or reads data.
'''

import unittest

from tools.probe_batch import summarize


_KINDS = ('early_unknown', 'later_unknown', 'has_reads', 'other_empty')
_INTRO_BUCKETS = ('missing', 'negative', 'zero', 'positive')
_BOOT_BINS = ('missing', 'zero', 'one', 'many')


def _row(kind, reads=0, state_code=None, boot_delta_s=None,
         intro_delta_s=None, intro_bucket='missing'):
    return {
        'kind': kind,
        'reads': reads,
        'state_code': state_code,
        'boot_delta_s': boot_delta_s,
        'intro_delta_s': intro_delta_s,
        'intro_bucket': intro_bucket,
    }


def _make_matrix_rows():
    profiles = (
        (None, None, 'missing'),
        (0, -86401, 'negative'),
        (1, 0, 'zero'),
        (86400, 86399, 'positive'),
    )
    kind_specs = (
        ('early_unknown', 0, (None, -3, 0)),
        ('later_unknown', 2, (None, -3, 0)),
        ('has_reads', 3, (None,)),
        ('other_empty', 0, (None,)),
    )
    rows = []
    for boot_delta_s, intro_delta_s, intro_bucket in profiles:
        for kind, reads, state_codes in kind_specs:
            for state_code in state_codes:
                rows.append(
                    _row(
                        kind=kind,
                        reads=reads,
                        state_code=state_code,
                        boot_delta_s=boot_delta_s,
                        intro_delta_s=intro_delta_s,
                        intro_bucket=intro_bucket,
                    )
                )
    return rows


_EMPTY_EXPECTED = {
    'counts': {
        'total': 0,
        'read_sum': 0,
        'kinds': {
            'early_unknown': 0,
            'later_unknown': 0,
            'has_reads': 0,
            'other_empty': 0,
        },
        'intro_buckets': {
            'missing': 0,
            'negative': 0,
            'zero': 0,
            'positive': 0,
        },
        'known_states': 0,
    },
    'early_unknown_count': 0,
    'early_unknown_missing_state': 0,
    'boot_bins': {'missing': 0, 'zero': 0, 'one': 0, 'many': 0},
    'state_histogram': {},
    'read_rows': 0,
}

_MATRIX_EXPECTED = {
    'counts': {
        'total': 32,
        'read_sum': 36,
        'kinds': {
            'early_unknown': 12,
            'later_unknown': 12,
            'has_reads': 4,
            'other_empty': 4,
        },
        'intro_buckets': {
            'missing': 8,
            'negative': 8,
            'zero': 8,
            'positive': 8,
        },
        'known_states': 16,
    },
    'early_unknown_count': 12,
    'early_unknown_missing_state': 4,
    'boot_bins': {'missing': 8, 'zero': 8, 'one': 8, 'many': 8},
    'state_histogram': {'-3': 8, '0': 8},
    'read_rows': 16,
}

_FIRST_HALF_EXPECTED = {
    'counts': {
        'total': 16,
        'read_sum': 18,
        'kinds': {
            'early_unknown': 6,
            'later_unknown': 6,
            'has_reads': 2,
            'other_empty': 2,
        },
        'intro_buckets': {
            'missing': 8,
            'negative': 8,
            'zero': 0,
            'positive': 0,
        },
        'known_states': 8,
    },
    'early_unknown_count': 6,
    'early_unknown_missing_state': 2,
    'boot_bins': {'missing': 8, 'zero': 8, 'one': 0, 'many': 0},
    'state_histogram': {'-3': 4, '0': 4},
    'read_rows': 8,
}

_SECOND_HALF_EXPECTED = {
    'counts': {
        'total': 16,
        'read_sum': 18,
        'kinds': {
            'early_unknown': 6,
            'later_unknown': 6,
            'has_reads': 2,
            'other_empty': 2,
        },
        'intro_buckets': {
            'missing': 0,
            'negative': 0,
            'zero': 8,
            'positive': 8,
        },
        'known_states': 8,
    },
    'early_unknown_count': 6,
    'early_unknown_missing_state': 2,
    'boot_bins': {'missing': 0, 'zero': 0, 'one': 8, 'many': 8},
    'state_histogram': {'-3': 4, '0': 4},
    'read_rows': 8,
}

_BOUNDARY_EXPECTED = {
    'counts': {
        'total': 8,
        'read_sum': 25,
        'kinds': {
            'early_unknown': 2,
            'later_unknown': 2,
            'has_reads': 2,
            'other_empty': 2,
        },
        'intro_buckets': {
            'missing': 1,
            'negative': 3,
            'zero': 2,
            'positive': 2,
        },
        'known_states': 4,
    },
    'early_unknown_count': 2,
    'early_unknown_missing_state': 0,
    'boot_bins': {'missing': 2, 'zero': 2, 'one': 1, 'many': 3},
    'state_histogram': {
        '-2147483648': 1,
        '2147483647': 1,
        '-9': 1,
        '9': 1,
    },
    'read_rows': 3,
}

_DUPLICATE_EXPECTED = {
    'counts': {
        'total': 3,
        'read_sum': 4,
        'kinds': {
            'early_unknown': 2,
            'later_unknown': 1,
            'has_reads': 0,
            'other_empty': 0,
        },
        'intro_buckets': {
            'missing': 0,
            'negative': 1,
            'zero': 2,
            'positive': 0,
        },
        'known_states': 3,
    },
    'early_unknown_count': 2,
    'early_unknown_missing_state': 0,
    'boot_bins': {'missing': 0, 'zero': 2, 'one': 1, 'many': 0},
    'state_histogram': {'0': 2, '-2': 1},
    'read_rows': 1,
}

_UNNUMBERED_EXPECTED = {
    'counts': {
        'total': 4,
        'read_sum': 5,
        'kinds': {
            'early_unknown': 1,
            'later_unknown': 1,
            'has_reads': 1,
            'other_empty': 1,
        },
        'intro_buckets': {
            'missing': 2,
            'negative': 1,
            'zero': 1,
            'positive': 0,
        },
        'known_states': 0,
    },
    'early_unknown_count': 1,
    'early_unknown_missing_state': 1,
    'boot_bins': {'missing': 1, 'zero': 1, 'one': 1, 'many': 1},
    'state_histogram': {},
    'read_rows': 2,
}


def _make_boundary_rows():
    return [
        _row(
            kind='early_unknown', reads=0, state_code=-2147483648,
            boot_delta_s=None, intro_delta_s=172799,
            intro_bucket='positive',
        ),
        _row(
            kind='early_unknown', reads=0, state_code=2147483647,
            boot_delta_s=172799, intro_delta_s=0, intro_bucket='zero',
        ),
        _row(
            kind='later_unknown', reads=7, state_code=-9,
            boot_delta_s=86400, intro_delta_s=-86400,
            intro_bucket='negative',
        ),
        _row(
            kind='later_unknown', reads=0, state_code=9,
            boot_delta_s=1, intro_delta_s=None, intro_bucket='missing',
        ),
        _row(
            kind='has_reads', reads=17, state_code=None,
            boot_delta_s=None, intro_delta_s=-172799,
            intro_bucket='negative',
        ),
        _row(
            kind='other_empty', reads=0, state_code=None,
            boot_delta_s=0, intro_delta_s=0, intro_bucket='zero',
        ),
        _row(
            kind='has_reads', reads=1, state_code=None,
            boot_delta_s=0, intro_delta_s=86400,
            intro_bucket='positive',
        ),
        _row(
            kind='other_empty', reads=0, state_code=None,
            boot_delta_s=172799, intro_delta_s=-172799,
            intro_bucket='negative',
        ),
    ]


def _make_duplicate_rows():
    return [
        _row(
            kind='early_unknown', reads=0, state_code=0,
            boot_delta_s=0, intro_delta_s=0, intro_bucket='zero',
        ),
        _row(
            kind='early_unknown', reads=0, state_code=0,
            boot_delta_s=0, intro_delta_s=0, intro_bucket='zero',
        ),
        _row(
            kind='later_unknown', reads=4, state_code=-2,
            boot_delta_s=1, intro_delta_s=-1, intro_bucket='negative',
        ),
    ]


def _make_unnumbered_rows():
    return [
        _row(kind='early_unknown'),
        _row(
            kind='later_unknown', reads=3, boot_delta_s=0,
            intro_delta_s=0, intro_bucket='zero',
        ),
        _row(kind='has_reads', reads=2, boot_delta_s=1),
        _row(
            kind='other_empty', boot_delta_s=2,
            intro_delta_s=-1, intro_bucket='negative',
        ),
    ]


def _add_summaries(left, right):
    left_counts = left['counts']
    right_counts = right['counts']
    histogram = dict(left['state_histogram'])
    for state_code, count in right['state_histogram'].items():
        histogram[state_code] = histogram.get(state_code, 0) + count
    return {
        'counts': {
            'total': left_counts['total'] + right_counts['total'],
            'read_sum': left_counts['read_sum'] + right_counts['read_sum'],
            'kinds': {
                key: left_counts['kinds'][key] + right_counts['kinds'][key]
                for key in _KINDS
            },
            'intro_buckets': {
                key: (left_counts['intro_buckets'][key] +
                      right_counts['intro_buckets'][key])
                for key in _INTRO_BUCKETS
            },
            'known_states': (left_counts['known_states'] +
                             right_counts['known_states']),
        },
        'early_unknown_count': (left['early_unknown_count'] +
                                right['early_unknown_count']),
        'early_unknown_missing_state': (left['early_unknown_missing_state'] +
                                        right['early_unknown_missing_state']),
        'boot_bins': {
            key: left['boot_bins'][key] + right['boot_bins'][key]
            for key in _BOOT_BINS
        },
        'state_histogram': histogram,
        'read_rows': left['read_rows'] + right['read_rows'],
    }


class ProbeBatchMatrixTests(unittest.TestCase):
    def _assert_invalid_cases(self, cases):
        for label, row in cases:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    summarize([row])

    def test_empty_input_returns_all_zero_counts_and_bins(self):
        self.assertEqual(summarize([]), _EMPTY_EXPECTED)

    def test_deterministic_kind_state_and_delta_matrix(self):
        rows = _make_matrix_rows()
        self.assertEqual(len(rows), 32)
        self.assertEqual(summarize(rows), _MATRIX_EXPECTED)

    def test_signed_32_bit_states_and_window_edges_are_included(self):
        self.assertEqual(summarize(_make_boundary_rows()), _BOUNDARY_EXPECTED)

    def test_unnumbered_rows_have_empty_histogram_and_zero_known_states(self):
        self.assertEqual(summarize(_make_unnumbered_rows()), _UNNUMBERED_EXPECTED)

    def test_duplicate_rows_are_counted_separately(self):
        self.assertEqual(summarize(_make_duplicate_rows()), _DUPLICATE_EXPECTED)

    def test_reversed_matrix_has_same_hand_computed_summary(self):
        rows = _make_matrix_rows()
        self.assertEqual(summarize(list(reversed(rows))), _MATRIX_EXPECTED)

    def test_batches_add_to_hand_computed_matrix_summary(self):
        rows = _make_matrix_rows()
        first_summary = summarize(rows[:16])
        second_summary = summarize(rows[16:])
        self.assertEqual(first_summary, _FIRST_HALF_EXPECTED)
        self.assertEqual(second_summary, _SECOND_HALF_EXPECTED)
        self.assertEqual(
            _add_summaries(first_summary, second_summary),
            _MATRIX_EXPECTED,
        )
        self.assertEqual(summarize(rows), _MATRIX_EXPECTED)

        for width in (1, 3, 7, 16):
            with self.subTest(width=width):
                combined = _EMPTY_EXPECTED
                for offset in range(0, len(rows), width):
                    chunk = rows[offset:offset + width]
                    combined = _add_summaries(combined, summarize(chunk))
                self.assertEqual(combined, _MATRIX_EXPECTED)

    def test_unknown_and_missing_row_keys_raise_value_error(self):
        base = _row(kind='later_unknown')
        extra_key = dict(base)
        extra_key['unknown_key'] = None
        missing_key = dict(base)
        del missing_key['intro_bucket']
        self._assert_invalid_cases((
            ('extra_key', extra_key),
            ('missing_key', missing_key),
        ))

    def test_read_and_state_inconsistencies_raise_value_error(self):
        self._assert_invalid_cases((
            ('early_unknown_with_reads', _row(kind='early_unknown', reads=1)),
            ('has_reads_with_zero_reads', _row(kind='has_reads', reads=0)),
            ('other_empty_with_reads', _row(kind='other_empty', reads=1)),
            (
                'has_reads_with_state',
                _row(kind='has_reads', reads=1, state_code=0),
            ),
            (
                'other_empty_with_state',
                _row(kind='other_empty', state_code=-1),
            ),
            ('negative_reads', _row(kind='later_unknown', reads=-1)),
        ))

    def test_unknown_kind_or_intro_bucket_value_raises_value_error(self):
        self._assert_invalid_cases((
            ('unknown_kind', _row(kind='unrecognized')),
            (
                'unknown_intro_bucket',
                _row(kind='other_empty', intro_bucket='middle'),
            ),
            ('non_string_kind', _row(kind=7)),
            ('non_string_intro_bucket', _row(kind='other_empty', intro_bucket=7)),
        ))

    def test_intro_bucket_must_correspond_to_intro_delta(self):
        self._assert_invalid_cases((
            (
                'missing_delta_with_zero_bucket',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=None, intro_bucket='zero'),
            ),
            (
                'negative_delta_with_missing_bucket',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=-1, intro_bucket='missing'),
            ),
            (
                'zero_delta_with_negative_bucket',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=0, intro_bucket='negative'),
            ),
            (
                'positive_delta_with_zero_bucket',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=1, intro_bucket='zero'),
            ),
        ))

    def test_delta_windows_and_combined_sum_raise_value_error(self):
        self._assert_invalid_cases((
            ('negative_boot_delta', _row(kind='later_unknown', boot_delta_s=-1)),
            ('boot_delta_above_maximum', _row(kind='later_unknown', boot_delta_s=172800)),
            (
                'intro_delta_below_minimum',
                _row(kind='later_unknown', intro_delta_s=-172800,
                     intro_bucket='negative'),
            ),
            (
                'intro_delta_above_maximum',
                _row(kind='later_unknown', intro_delta_s=172800,
                     intro_bucket='positive'),
            ),
            (
                'nonnull_deltas_sum_above_maximum',
                _row(kind='later_unknown', boot_delta_s=86400,
                     intro_delta_s=86401, intro_bucket='positive'),
            ),
        ))

    def test_state_code_outside_signed_32_bit_range_raises_value_error(self):
        self._assert_invalid_cases((
            (
                'below_signed_32_bit_minimum',
                _row(kind='early_unknown', state_code=-2147483649),
            ),
            (
                'above_signed_32_bit_maximum',
                _row(kind='early_unknown', state_code=2147483648),
            ),
        ))

    def test_boolean_pseudo_integers_raise_value_error(self):
        self._assert_invalid_cases((
            ('reads_true', _row(kind='later_unknown', reads=True)),
            ('reads_false', _row(kind='later_unknown', reads=False)),
            ('state_false', _row(kind='early_unknown', state_code=False)),
            ('state_true', _row(kind='later_unknown', state_code=True)),
            ('boot_false', _row(kind='later_unknown', boot_delta_s=False)),
            ('boot_true', _row(kind='later_unknown', boot_delta_s=True)),
            (
                'intro_false',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=False, intro_bucket='zero'),
            ),
            (
                'intro_true',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=True, intro_bucket='positive'),
            ),
        ))

    def test_non_integer_numeric_fields_raise_value_error(self):
        self._assert_invalid_cases((
            ('reads_float', _row(kind='later_unknown', reads=1.0)),
            ('state_float', _row(kind='early_unknown', state_code=0.0)),
            ('boot_float', _row(kind='later_unknown', boot_delta_s=1.0)),
            (
                'intro_float',
                _row(kind='later_unknown', boot_delta_s=0,
                     intro_delta_s=0.0, intro_bucket='zero'),
            ),
        ))


if __name__ == '__main__':
    unittest.main()
