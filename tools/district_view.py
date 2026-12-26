"""Local HTML export. Motion is simulated at 60 Hz with 20 Hz decisions."""
import argparse
import json
from pathlib import Path

from tools.district import setup, corner, rolling, ROUTES, PROFILES, district_boxes
from tools.parkour import Parkour
from tools.pilot_sim import HZ


def replay(name, profile, reverse, policy=corner):
    trial, yaw = setup(name,profile,reverse)
    runner = Parkour(physics=PROFILES[profile], trial=trial)
    obs = runner.reset(yaw)
    frames = []
    while True:
        s = runner.env.state
        frames.append([*(round(x,3) for x in s.pos),round(s.speed,2),round(s.vel[2],2),
                       len(s.entries),int(s.grounded),s.events])
        if s.end:
            return dict(frames=frames,end=s.end)
        if s.tick%3 == 0:
            action = policy(obs)
        obs,_,_,_ = runner.step(action, ticks=1)


def turns(name, reverse, frames):
    route = ROUTES[name][::-1] if reverse else ROUTES[name]
    out = []
    for i in range(1,len(route)-1):
        if route[i]-route[i-1] == route[i+1]-route[i]:
            continue
        start = next((t for t,f in enumerate(frames) if f[5]==i),None)
        if start is None:
            break
        # Half a second from entering the gate, including the decision phase.
        window = frames[start:start+HZ//2]
        if len(window) < HZ//2:
            break
        out.append(dict(gate=i,start=start,low=min(f[3] for f in window),
                        stopped=sum(f[3]==0 for f in window)))
    return out


def capture(name,profile,reverse,policy):
    run = replay(name,profile,reverse,policy)
    run["turns"] = turns(name,reverse,run["frames"])
    return run


def render():
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    data = dict(boxes=district_boxes(),routes=ROUTES,hz=HZ,
                profiles={k:[v.gravity,v.ground_takeoff] for k,v in PROFILES.items()},
                runs={policy.__name__:{n:{p:[capture(n,p,r,policy) for r in (False,True)]
                                            for p in PROFILES} for n in ROUTES}
                      for policy in (rolling,corner)})
    raw = json.dumps(data,allow_nan=False,separators=(",",":"))
    return template.replace("/*DATA*/null", raw.replace("<",r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    path = parser.parse_args().output
    if path.suffix.lower() != ".html" or path.exists():
        parser.error("specify an unused HTML output")
    page = render()
    with path.open("x",encoding="utf-8",newline="\n") as stream:
        stream.write(page)
