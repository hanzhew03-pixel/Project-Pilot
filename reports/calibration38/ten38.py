"""Rescore the same 54 full development groups with the temporary boundary rule."""
from boundary import here, sys, json, Path, patch, sub, boundary
sys.path.insert(0,str(here.parent/'calibration37'))
import baseline


def run(root):
    frozen=json.loads((here.parent/'calibration37/scores.json').read_bytes())
    walls=json.loads((here/'boundary.json').read_bytes())
    # baseline.run also handles supplementary wall groups. Already replayed here.
    with patch.object(baseline,'ledger',return_value={}), patch.object(sub,'wall_vertical_exact_step',boundary):
        rows=baseline.run(root)
    if len(rows)!=54:
        raise ValueError('ten-skill coverage')
    out={}
    for sid,row in rows.items():
        if row['wall_run']['score']!=round(walls[sid][1][0],8):
            raise ValueError(sid)
        out[sid]={k:r for k,r in row.items() if r!=frozen[sid][k]}
    return out


if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        rows=json.loads((here.parent/'calibration37/scores.json').read_bytes())
        delta=json.loads((here/'ten.json').read_bytes())
        for sid,r in delta.items():
            rows[sid].update(r)
        print(sum(not v['misses'] for k in delta for v in rows[k].values()),
              sum(all(not v['misses'] for v in rows[k].values()) for k in delta))
        print({k:sum(k in r for r in delta.values()) for k in baseline.l.motion_gate.REQUIRED})
