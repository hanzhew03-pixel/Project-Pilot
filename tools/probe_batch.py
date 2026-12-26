'''Offline aggregate-derived diagnostics for anonymous probe rows.'''

from tools.probe_diagnostics import aggregate

__all__ = ['summarize']


def summarize(rows):
    '''Return aggregate counts and derived offline diagnostics.'''
    counts = aggregate(rows)

    early_unknown_count = 0
    early_unknown_missing_state = 0
    boot_bins = {'missing': 0, 'zero': 0, 'one': 0, 'many': 0}
    state_counts = {}
    read_rows = 0

    for row in rows:
        if row['kind'] == 'early_unknown':
            early_unknown_count += 1
            if row['state_code'] is None:
                early_unknown_missing_state += 1

        boot_delta_s = row['boot_delta_s']
        if boot_delta_s is None:
            boot_bins['missing'] += 1
        elif boot_delta_s == 0:
            boot_bins['zero'] += 1
        elif boot_delta_s == 1:
            boot_bins['one'] += 1
        else:
            boot_bins['many'] += 1

        state_code = row['state_code']
        if state_code is not None:
            state_counts[state_code] = state_counts.get(state_code, 0) + 1

        if row['reads'] > 0:
            read_rows += 1

    state_histogram = {
        str(state_code): state_counts[state_code]
        for state_code in sorted(state_counts)
    }

    return {
        'counts': counts,
        'early_unknown_count': early_unknown_count,
        'early_unknown_missing_state': early_unknown_missing_state,
        'boot_bins': boot_bins,
        'state_histogram': state_histogram,
        'read_rows': read_rows,
    }
