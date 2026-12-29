"""Recompute PR 2 development summaries with the Python standard library."""
import json
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parent
traces, results = [json.loads((root / f).read_bytes()) for f in ('traces.json', 'ab.json')]
assert len(traces) == len(results) == 28
idle = []
for index, (trace, result) in enumerate(zip(traces, results), 1):
    assert index == trace['trial_id'] == result['trial_id']
    assert trace['action'] == result['action']
    rows = trace['samples']
    assert [r['seq'] for r in rows] == list(range(len(rows)))
    assert rows[trace['origin_seq']]['pos_hu'] == [0, 0, 0]
    assert all(edge['key'] in ('jump', 'W') and 0 <= edge['seq'] < len(rows)
               for edge in trace['host_edges'])
    if trace['action'] == 'turn':
        assert trace['yaw_span_s'] >= .45
    else:
        edges = [e for e in trace['engine_edges'] if e['event_kind'] != 'axis_rise']
        assert [e['event_kind'] for e in edges] == ['wall_start', 'key_release', 'wall_detach']
        assert trace['pre_contact_sample']['seq'] < edges[0]['seq']
        idle.extend(q['vz'] for q in trace['idle_diagnostic'])
assert len(idle) == 10


def errors(rows):
    return [round(mean(abs(v[i] - v[0]) for v in rows), 4) for i in (1, 2)]


for action in ('turn', 'wall'):
    data = [q['metrics'] for q in results if q['action'] == action]
    print(action, len(data))
    for key in data[0]:
        print(key, errors([row[key] for row in data]))
print('idle gravity/decay', errors(idle))
