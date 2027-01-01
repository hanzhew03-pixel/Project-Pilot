"""Recheck the development summary without game files or the training environment."""
from pathlib import Path
import json
import math
from statistics import mean

here = Path(__file__).parent
rows = json.loads((here/'results33.json').read_bytes())
cfg = json.loads((here.parents[1]/'tools/headless_arena/config_motion_90_v1_frozen.json').read_bytes())
assert len(rows) == 38
for sync in (False, True):
    values = [r['jump_down'][0] for r in rows.values() if 'jump_down' in r
              and (r['duck_minus_jump_ms'] or 0) >= 0 and (r['duck_minus_jump_ms']==0)==sync]
    target = cfg['kick_out'] + sync*cfg['wall_detach']['outward']
    assert len(values)==7 and max(abs(x-target) for x in values)<1
    print('sync',sync,'mean',round(mean(values),3),'MAE',round(mean(abs(x-target) for x in values),3))
for i in range(1,7):
    r=rows['3_'+str(i)]
    assert r['gain_changes'][1:]==[[0.,.4],[3.26667,0.]]
    assert 3.14 < r['last_active'] < 3.17
for key in ['4_1','4_7']:
    r=rows[key]
    assert [e[0] for e in r['edges']]==['wall_start','land','wall_end']
    assert r['edges'][0][1]==r['edges'][1][1]
    a=r['trace'][6:12]
    assert all(x[8] for x in a)
    assert abs(a[0][4])<1 and a[0][5]>340
    assert a[-1][4]>300 and abs(a[-1][5])<60
    assert a[-1][1]-a[1][1]>60 and max(abs(x[2]-a[1][2]) for x in a[1:])<.2
    speeds=[math.hypot(*x[4:6]) for x in a]
    print(key,'entry, sampled minimum, recovery HU/s',*[round(x,2) for x in (speeds[0],min(speeds),speeds[-1])])
