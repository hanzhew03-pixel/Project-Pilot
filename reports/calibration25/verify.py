"""Recompute candidate statistics only, without modifying the manifest."""
from pathlib import Path
import json
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from tools import motion_gate as g

def unique(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)

def read(path):
    return json.loads(path.read_bytes(),object_pairs_hook=unique)

d=read(here/'metrics.json')
manifest=read(here.parent/'calibration24/round2.json')['plan']['manifest']
if list(d)!=manifest['sessions'] or len(d)!=g.TRIALS:
    raise ValueError("session mismatch")
joint=items=0
for sid,row in d.items():
    if row.keys()!=g.REQUIRED.keys():
        raise ValueError("skill mismatch")
    wins=0
    for skill,v in row.items():
        score,match=g._exact_score(skill,v['real'],v['sim'])
        ok=match and v['direction'] is True and score>=g.MINIMUM
        if ok is not v['passed']:
            raise ValueError("score mismatch")
        wins+=int(ok)
        if not ok:
            print(sid,skill,round(float(score),6))
    items+=wins
    joint+=int(wins==len(g.REQUIRED))
print('items',items,'joint',joint,'lower95',g.lower95(joint,len(d)))
