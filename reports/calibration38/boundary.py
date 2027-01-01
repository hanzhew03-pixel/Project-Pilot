"""Counterfactual only. Keep the rate selected at substep start for that whole substep."""
from segment import here, sys, json, Path, l, mean, sub, boundary
from unittest.mock import patch
sys.path.insert(0,str(here.parent/'calibration34'))
from replay import evaluate
def replay(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    out={}
    for sid,variants in json.loads((here.parent/'calibration36/wall.json').read_bytes()).items():
        path=root/sid.split('_')[0]/(sid+'.log')
        tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
        with patch.object(sub,'wall_vertical_exact_step',boundary):
            score,_=evaluate(arena,tr,False)
        out[sid]=[variants[0],score]
    return out

def report(rows):
    for j in [0,1]:
        print(j,sum(r[j][0]>=.9 for r in rows.values()),*[round(mean(abs(r[j][k]) for r in rows.values()),5) for k in (2,3,4)])
    for sid,(a,b) in rows.items():
        if min(a[0],b[0])<.9:print(sid,round(a[0],5),round(b[0],5),round(b[3]-a[3],4))

if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(replay(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:report(json.loads((here/'boundary.json').read_bytes()))
