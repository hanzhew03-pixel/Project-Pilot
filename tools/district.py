"""Original 4x4 rooftop district. Analytic edges are filters, not successful runs."""
from collections import Counter
from math import atan2, degrees
import json

from tools.parkour import guide, Keys
from tools.pilot_sim import Course, RUN_SPEED
from tools.roof_drill import PROFILES
from tools.roof_stress import play, Scenario
from tools.route_graph import edges
from tools.urban_arena import Trial

# Each row is south to north. Coordinates, routes and elevation are synthetic.
ELEVATIONS = ((92,108,116,100), (104,120,100,88),
              (92,104,112,96), (108,88,100,116))
ROUTES = {"switchback": (0,1,2,3,7,6,5,4,8,9,10,11,15,14,13,12),
          "spiral": (0,1,2,3,7,11,15,14,13,12,8,4,5,6,10,9),
          "steps": (0,1,5,6,10,11,15),
          "market": (4,0,1,5,9,8,12,13,14,10,6,2,3,7,11,15)}
PITCH = 460


def center(i):
    if type(i) is not int or not 0 <= i < 16:
        raise ValueError("invalid roof")
    y,x = divmod(i,4)
    return x*PITCH, y*PITCH, ELEVATIONS[y][x]


def radius(i):
    return 184+4*((i*7)%4)


def district_boxes():
    result = []
    for i in range(16):
        x,y,z = center(i)
        r = radius(i)
        result.append(((x-r,y-r,-40),(x+r,y+r,z)))
    return tuple(result)


def graph(physics, margin=24, speed=RUN_SPEED):
    links = set()
    for axis in (0,1):
        for row in range(4):
            ids = [row*4+j if axis==0 else j*4+row for j in range(4)]
            line = [(center(i)[axis]-radius(i),center(i)[axis]+radius(i),center(i)[2])
                    for i in ids]
            for a,b in edges(line,speed,physics.gravity,physics.ground_takeoff,margin):
                if abs(a-b) == 1:
                    links.add((ids[a],ids[b]))
    return links


def build(route, physics):
    route = tuple(route)
    if not 5 <= len(route) <= 16 or len(set(route)) != len(route):
        raise ValueError("expected 5 to 16 distinct roofs")
    points = tuple(map(center,route))
    if not set(zip(route,route[1:])) <= graph(physics):
        raise ValueError("route includes unsupported transfer")
    # A fall cuts off the run below roof level, before reaching street level.
    course = Course(points[0],1800,10,district_boxes())
    targets = tuple((f"roof_{i}",center(i)) for i in route[1:])
    return Trial(course,targets,frozenset(k for k,_ in targets))


def corner(obs):
    """Brake during a sharp change of heading. No coordinates or future route."""
    x,y,_ = obs["goal"]
    angle = degrees(atan2(y,x))
    aligned = abs(angle) < 15
    return Keys(w=aligned, yaw=max(-1.,min(1.,angle/18)),
                jump=aligned and obs["grounded"] and obs["floor"]>18)


def rolling(obs):
    """Aim movement toward the next roof while yaw catches up."""
    x,y,_ = obs["goal"]
    angle = degrees(atan2(y,x))
    return steer(obs,angle)


def steer(obs,angle):
    a = abs(angle)
    return Keys(w=a<67.5,s=a>112.5,a=-157.5<angle<=-22.5,d=22.5<=angle<157.5,
                yaw=max(-1.,min(1.,angle/18)),
                jump=a<15 and obs["grounded"] and obs["floor"]>18)


def setup(name, profile, reverse):
    physics = PROFILES[profile]
    route = ROUTES[name][::-1] if reverse else ROUTES[name]
    trial = build(route,physics)
    p,q = map(center,route[:2])
    yaw = round(degrees(atan2(q[1]-p[1],q[0]-p[0])))
    return trial, yaw


def race(name, profile="public", reverse=False, policy=corner, record=False):
    trial, yaw = setup(name,profile,reverse)
    return play(trial,Scenario(20,0,yaw=yaw,delay=0),physics=PROFILES[profile],
                policy=policy,record=record)


def grid(policy=corner):
    failed = []
    ends = Counter()
    for name in ROUTES:
        for profile in PROFILES:
            for reverse in (False,True):
                r = race(name,profile,reverse,policy)
                if r["end"] != "finish":
                    failed.append((name,profile,reverse,r["gates"]))
                ends[r["end"]] += 1
    return dict(outcomes=dict(ends),failures=failed)


if __name__ == "__main__":
    for policy in (guide, corner):
        print(json.dumps(dict(policy=policy.__name__,**grid(policy))), flush=True)
