"""Wall release A/B. Relative units, no game binaries or map needed."""
from pathlib import Path
import csv
import math
import sys

import numpy as np


def predict(row, mode, cfg, integrate):
    hz = cfg["hz"]
    rate = cfg["wall_substep"]["rate"]
    host = row["host_up"]
    if mode == "host":
        release = math.ceil(host*hz)/hz
    elif mode == "native":
        release = math.ceil(host*rate)/rate
    elif mode == "fraction":
        release = host
    elif mode == "script":
        # Diagnostic only. A six-decimal engine callback is not a host input.
        release = round(row["script_up"]*hz)/hz
    else:
        raise ValueError(mode)
    args = dict(level=cfg["level_wall"], pitched=True, view_pitch=row["pitch"])
    dt = release-row["entry"]
    if not 0 < dt < cfg["wall_limit"]:
        raise ValueError("outside single-wall segment")
    d,z,v,w,*_ = integrate(row["along"],row["vz"],cfg["wall_speed"],dt,cfg,**args)
    dx,dz,_,up,*_ = integrate(v,w,0.,1/rate,cfg,**args)
    return z+dz,d+dx,up


def main(folder):
    sys.path.insert(0,str(folder))
    from substep11 import wall_step_substep
    import motion
    cfg=motion.load(folder/"config_candidate_substep11.json")
    with Path(__file__).with_suffix(".csv").open(newline="") as src:
        raw=list(csv.DictReader(src))
    if len(raw)!=18 or len({(r["series"],r["trial"]) for r in raw})!=18:
        raise ValueError("incomplete or duplicate observations")
    rows=[{k:float(v) for k,v in r.items() if k!="series"} for r in raw]
    obs=np.array([[r["measured_"+k] for k in ("z","along","vz")] for r in rows])
    for rule in ("end","trapezoid"):
        cfg["wall_substep"]["height_rule"]=rule
        for mode in ("host","native","fraction","script"):
            values=[predict(r,mode,cfg,wall_step_substep) for r in rows]
            err=abs(np.asarray(values)-obs)
            ok=np.all(err<=0.1*abs(obs),axis=1)
            print(rule,mode,int(ok.sum()),len(rows),err.mean(0).round(4))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
