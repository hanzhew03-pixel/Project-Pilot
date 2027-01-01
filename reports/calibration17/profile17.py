"""Isolated straight wall model. Fit on first eight only, never a live control."""
from wall17 import np, math, initial, actual, arena, runs, support


def elapsed(rr):
    # Training only: align script samples by integrated tangent displacement.
    # Scale the internal times to the two callback endpoints once.
    t = [0.]
    for a, b in zip(rr, rr[1:]):
        if b["along"] < a["along"] or b["tangent"] + a["tangent"] <= 0:
            raise ValueError("nonmonotone wall")
        t.append(t[-1]+2*(b["along"]-a["along"])/(b["tangent"]+a["tangent"]))
    return np.array(t)*rr[-1]["dt"]/t[-1]


def rapid(c, u, v):
    return math.hypot(u, v) > c["wall_speed"]


def fit(batch, c):
    """Two regimes, shared parameters within each, equal trajectory weights."""
    result = {}
    for high in (False, True):
        rows = []
        for rr in batch:
            dt, _, _, u, v = initial(rr, c)
            if rapid(c, u, v) != high:
                continue
            times = elapsed(rr)
            for q, ts in zip(rr[1:], times[1:]):
                if ts > dt:
                    rows.append([ts-dt, u, v, q["tangent"], q["vertical"], 1/math.sqrt(len(rr)-1)])
        t, u, v, along, vertical, w = np.array(rows).T
        target = c["wall_speed"]
        speeds = np.arange(.1, 5.01, .01)
        def horizontal(k):
            return target+(u-target)*(np.exp(-k*t) if high else np.maximum(0., 1-k*t))
        rate = min(speeds, key=lambda k: np.linalg.norm((horizontal(k)-along)*w))
        # Slower entry: gravity changes smoothly across the rise, with a
        # shared zero-crossing time. Rapid entry: damped rise plus a drift.
        options = []
        for k in (np.arange(5., 21., .1) if high else np.arange(.5, .801, .005)):
            if high:
                base = v*np.exp(-k*t)
                design = np.stack([1-np.exp(-k*t), t], axis=1)
            else:
                s = t/k
                base = v*(1-s)
                design = np.stack([s*(1-s), v*s*(1-s)], axis=1)
            params = np.linalg.lstsq(w[:,None]*design, w*(vertical-base), rcond=None)[0]
            options.append((np.linalg.norm(w*(vertical-base-design@params)), k, *params))
        result[high] = tuple(map(float, (rate, *min(options)[1:])))
    return result


def profile(t, u, v, target, params):
    high = math.hypot(u, v) > target
    rate, k, a, b = params[high]
    if not (0 <= t <= .8 and 0 < u < target and v > 0):
        raise ValueError("outside short wall window")
    if high:
        decay = math.exp(-k*t)
        vz = (v-a)*decay+a+b*t
        dz = (v-a)*(1-decay)/k+a*t+.5*b*t*t
        vt = target+(u-target)*math.exp(-rate*t)
        dx = target*t+(u-target)*(1-math.exp(-rate*t))/rate
    else:
        s = t/k
        shape = a+b*v
        vz = v*(1-s)+shape*s*(1-s)
        dz = v*t*(1-s/2)+shape*t*(s/2-s*s/3)
        vt = target+(u-target)*max(0., 1-rate*t)
        active = min(t, 1/rate)
        dx = target*t+(u-target)*active*(1-rate*active/2)
    return np.array([dx, dz, vt, vz])


def predict(rr, c, params):
    if not support(rr):
        raise ValueError("unsupported contact")
    dt, x, z, u, v = initial(rr, c)
    return profile(rr[-1]["dt"]-dt, u, v, c["wall_speed"], params)+[x,z,0,0]


def cases():
    return list(runs("wall17.csv")), list(runs("past17.csv"))


def main():
    c = arena().cfg
    new, old = cases()
    train = [rr for i,rr in new[:8]]
    params = fit(train, c)
    print(params)
    for name, batch in (("development",new[:8]),("later",new[8:]),("previous",old)):
        err = []
        for i,rr in batch:
            if support(rr):
                diff = predict(rr,c,params)-actual(rr)
                print(name, i, np.round(diff,2))
                err.append(abs(diff))
        print(name,"MAE",np.round(np.mean(err,axis=0),3))


if __name__ == "__main__":
    main()
