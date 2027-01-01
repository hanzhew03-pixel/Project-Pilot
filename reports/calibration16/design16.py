"""Excluded design audit only. No runnable manifest and no changes to frozen files."""
from collections import Counter
from fractions import Fraction
import json
import random

from replay16 import l,SRC
from tools.physics_confidence import lower95


def proposal(seed=20261231):
    """Block both order and travel direction, randomize within each block."""
    rng=random.Random(seed)
    cells=[(sign,first) for sign in (-1,1) for first in (False,True)]
    design=[]
    for _ in range(12):
        block=cells.copy()
        rng.shuffle(block)
        design.extend(block)
    return design


def audit():
    motion=json.loads((SRC/'motion_90_v1_manifest.json').read_bytes())
    stim=json.loads((SRC/'stim_motion_v1_manifest.json').read_bytes())
    m=motion["manifest"]
    if motion!=json.loads(json.dumps(l.build_frozen_motion_90_plan(m["revision"],seed=motion["seed"]))):
        raise ValueError("frozen motion generation mismatch")
    if stim!=l.build_frozen_stim_plan(stim["revision"],seed=stim["seed"]):
        raise ValueError("frozen Stim generation mismatch")
    if len(m["sessions"])!=46 or len(set(m["sessions"]))!=46 or set(m["excluded"])&set(m["sessions"]):
        raise ValueError("invalid session ledger")
    print("reviewed",m["reviewed"],"motion",len(m["sessions"]),"pairs",len(stim["sessions"]))
    print("frozen",Counter((q['wall_sign'],q['pair_order'][0]) for q in stim['sessions']))
    print("design only",Counter(proposal()))
    for n in (12,28,29,46,48):
        print(n,"all",round(lower95(n,n),6),"one miss",round(lower95(n-1,n),6))
    minimum=next(n for n in range(1,101) if lower95(n,n)>=float(Fraction(9,10)))
    print("minimum with no failures",minimum)


if __name__=="__main__":
    audit()
