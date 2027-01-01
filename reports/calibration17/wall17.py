"""Wall phase only, measured entry and kick time. No controls after kick."""
import math
import csv
from pathlib import Path
import numpy as np
from diagnose17 import arena
from entry17 import predict
from substep11 import wall_vertical_exact_step

HERE = Path(__file__).resolve().parent


def runs(name):
    table = {}
    with (HERE/name).open() as f:
        for row in csv.DictReader(f):
            event = row.pop("event")
            q = {k:float(v) for k,v in row.items()}
            if not all(math.isfinite(v) for v in q.values()):
                raise ValueError("non-finite")
            table.setdefault(int(q["case"]), []).append(dict(q, event=event))
    for i, rr in table.items():
        if rr[0]["event"] != "land" or rr[-1]["event"] != "kick" or rr[-1]["dt"] <= 0:
            raise ValueError("events")
        yield i, rr


def support(rr):
    b = rr[0]
    return b["contacts"] == 1 and b["low"] == 1 and b["vertical"] < 0


def initial(rr, c):
    b = rr[0]
    dt = 1/c["start_hz"]
    vt = b["tangent"]
    vz = predict(b["vertical"], dt, b["low"], "fall")
    return dt, vt*dt, dt*(b["vertical"]-.5*c["gravity"]*dt), vt, vz


def fit(train, c):
    # Integral regression on event endpoints. No finite differences on script samples.
    A, B = [], []
    for rr in train:
        t0, x, z, u, v = initial(rr, c)
        end = rr[-1]
        t = end["dt"]-t0
        gap = c["wall_speed"]*t-(end["along"]-x)
        A.append([gap, end["tangent"]-u])
        B.append([-t, z-end["height"], gap, end["vertical"]-v])
    a = np.array(A)
    b = np.array(B)
    rate = a[:,0]@a[:,1]/(a[:,0]@a[:,0])
    coeff = np.linalg.lstsq(b[:,:3], b[:,3], rcond=None)[0]
    return (rate, *coeff)


def solve(rr, c, law, params=None):
    target = c["wall_speed"]
    if law == "original":
        t0, x, z, u, v = 0., 0., 0., rr[0]["tangent"], rr[0]["vertical"]
    else:
        t0, x, z, u, v = initial(rr, c)
    t = rr[-1]["dt"]-t0
    if not t > 0:
        raise ValueError("nonpositive interval")
    if law == "coupled":
        rate, g, damping, coupling = params
        a = math.exp(-rate*t)
        b = math.exp(-damping*t)
        gap = target-u
        dx = target*t-gap*(1-a)/rate
        end = v*b-g*(1-b)/damping+coupling*gap*(a-b)/(damping-rate)
        dz = (v-end-g*t+coupling*(target*t-dx))/damping
        return np.array([x+dx, z+dz, target-gap*a, end])
    if law not in ("original", "impulse"):
        raise ValueError("law")
    level = c["level_wall"]
    while t > 1e-10:
        step = min(t, 1/c["wall_substep"]["rate"])
        u = target+(u-target)*math.exp(-c["wall_decay"]*step)
        end = wall_vertical_exact_step(v, step, c["wall_vertical_decay"], level["sink"],
                                       level["rise_cutoff"], level["rise_decay"])
        x += u*step
        z += .5*(v+end)*step
        v = end
        t -= step
    return np.array([x, z, u, v])


def actual(rr):
    return np.array([rr[-1][k] for k in ("along", "height", "tangent", "vertical")])


def main():
    c = arena().cfg
    new = list(runs("wall17.csv"))
    old = list(runs("past17.csv"))
    train = [rr for i, rr in new if i <= 8 and support(rr)]
    params = fit(train, c)
    print("coupled rate g damping coupling", np.round(params, 5))
    for name, batch in (("development",new[:8]),("later",new[8:]),("previous",old)):
        eligible = [rr for i, rr in batch if support(rr)]
        print(name, len(eligible), "unsupported", [i for i,rr in batch if not support(rr)])
        for law in ("original", "impulse", "coupled"):
            err = [abs(solve(rr,c,law,params)-actual(rr)) for rr in eligible]
            print(law, np.round(np.mean(err,axis=0),3))
        for rr in eligible:
            _, _, _, u, v = initial(rr,c)
            print(int(rr[0]["case"]), round(math.hypot(u,v),2),
                  *(round(solve(rr,c,law,params)[1]-actual(rr)[1],2)
                    for law in ("original", "impulse", "coupled")))


if __name__ == "__main__":
    main()
