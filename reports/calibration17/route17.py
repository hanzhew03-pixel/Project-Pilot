"""Single reset per trajectory, from the first wall contact. No state corrections."""
import csv
import json
import math
import sys
import tempfile
from pathlib import Path
from statistics import mean
from diagnose17 import HERE
from live17 import read
import live_gate_runner11 as r


def configure(e, mode):
    if mode not in ("baseline","gate","wall","projection"):
        raise ValueError("mode")
    cfg = json.loads(r.DEFAULT_CANDIDATE_CONFIG.read_bytes())
    if mode != "baseline":
        cfg["post_kick_trial"] = json.loads((HERE/"settings17.json").read_bytes())
    if mode in ("wall", "projection"):
        cfg["entry_trial"] = json.loads((HERE/"wall17.json").read_bytes())
    if mode == "projection":
        cfg["kick_projection_min"] = .93
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"trial.json"
        path.write_text(json.dumps(cfg))
        e.reload(path)
    return e


def replay(e, b):
    hz = e.cfg["hz"]
    e.reset([b["x"], b["y"], b["z"]], crouch=True)
    e.vel[:] = [b["vx"], b["vy"], b["vz"]]
    yaw = view = b["yaw"]
    k = round(b["kick"]*hz)
    q = k+round(b["edge2"]*hz)
    d = k+round(b["release"]*hz)
    a = k+round(b["stim"]*hz) if b["stim"] else -1
    if not (0 < k < d < q < 5*hz and (a == -1 or k < a < q)):
        raise ValueError("bad schedule")
    row = {"id":int(b["i"]), "n":0}
    for j in range(q+1):
        if j == k:
            row.update(z=e.feet[2]-b["z"]-b["dz"], vt=e.vel[1]-b["tangent"],
                       vz=e.vel[2]-b["vertical"])
        old = view
        if e.wall_normal is not None:
            view = e.passive_wall_yaw(yaw)
        low = j == 0 or j >= max(k+1,d-2)
        e.step((int(j<d),0), sprint=j<d, crouch=low, jump=j in (k,q),
               wall_side=(1,0,0) if j<=k else None, tactical=j==a,
               view_pitch=0., view_yaw=view, view_yaw_start=old,
               jump_offset=(b["edge2"]-(q-k)/hz) if j==q else None)
        if "wall" in e.events:
            row["n"] += 1
        if j == k:
            row["kick"] = int("kick" in e.events)
        if j > k and "land" not in row and r.gx._arena_grounded(e) and e.wall_normal is None:
            row.update(land=(j+1-k)/hz-b["flight"], v=math.hypot(*e.vel[:2])-b["land_v"])
        if j == q:
            row.update(jump=int("jump" in e.events), air=math.hypot(*e.vel[:2]))
    if "land" not in row:
        raise ValueError("unresolved floor")
    row["match"] = int(row["n"]==b["contacts"] and row["jump"] and row["kick"])
    return row


def compare(path):
    with path.open() as f:
        starts = [{k:float(v) for k,v in rec.items()} for rec in csv.DictReader(f)]
    obs = read()
    if [q["i"] for q in starts] != list(range(1,len(obs)+1)):
        raise ValueError("source order")
    e = r.Arena(r.Geometry(r.DEFAULT_ANGEL_CITY_ROOT),r.DEFAULT_CANDIDATE_CONFIG)
    for mode in ("baseline","gate","wall","projection"):
        configure(e,mode)
        for b, live in zip(starts,obs,strict=True):
            row = replay(e,b)
            row["air"] -= live["air"]
            yield dict(mode=mode, **row)


def summary(data):
    for name in ("baseline","gate","wall","projection"):
        rows = [r for r in data if r["mode"]==name]
        if [int(r["id"]) for r in rows] != list(range(1,13)):
            raise ValueError("incomplete")
        for group in (rows, [r for r in rows if float(r["match"])==1]):
            print(name,len(group),*(round(mean(abs(float(r[k])) for r in group),4)
                                    for k in ("z","vt","vz","land","v","air")))


if __name__ == "__main__":
    if len(sys.argv)==2:
        writer = csv.DictWriter(sys.stdout, fieldnames="mode id n z vt vz kick land v jump air match".split(),
                                lineterminator="\n")
        writer.writeheader()
        for row in compare(Path(sys.argv[1])):
            writer.writerow({k: round(float(v),6) if k not in ("mode","id") else v for k,v in row.items()})
    else:
        with (HERE/"residual17.csv").open(encoding="utf-8-sig") as f:
            summary(list(csv.DictReader(f)))
