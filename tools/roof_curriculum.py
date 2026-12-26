"""Original city block suite for 60 Hz motion and variable-rate decisions."""
from collections import Counter
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import re

from tools.parkour import Parkour, guide
from tools.pilot_sim import Course, HZ
from tools.roof_drill import PROFILES
from tools.urban_arena import Trial
from tools.check_observations import unique

DATA = Path(__file__).with_name("roof_courses.json")


@dataclass(frozen=True)
class RoofLine:
    name: str
    platforms: tuple

    def trial(self, reverse=False):
        if type(reverse) is not bool:
            raise ValueError("invalid direction")
        boxes = tuple(((lo, -94, -72), (hi, 94, z)) for lo, hi, z in self.platforms)
        centers = [((lo+hi)/2, 0, z) for lo, hi, z in self.platforms]
        centers[0] = (0, 0, 64)
        if reverse:
            centers.reverse()
        targets = tuple((f"gate_{i}", p) for i, p in enumerate(centers[1:], 1))
        course = Course(centers[0], boxes[-1][1][0]+1, -160, boxes)
        return Trial(course, targets, frozenset(k for k, _ in targets))


def validate(item):
    if not isinstance(item, dict) or set(item) != {"id", "platforms", "g", "v0"}:
        raise ValueError("unexpected schema")
    name, platforms = item["id"], item["platforms"]
    if (not isinstance(name, str) or not re.fullmatch("[a-z_]{1,40}", name)
            or (item["g"], item["v0"]) != (600, 298)
            or type(platforms) is not list or len(platforms) != 5
            or platforms[0] != [-140, 240, 64]):
        raise ValueError("invalid roof line")
    for i, row in enumerate(platforms):
        if type(row) is not list or len(row) != 3 or not all(type(n) is int for n in row):
            raise ValueError("invalid platform")
        if i:
            x, y, z = row
            _, last, top = platforms[i-1]
            if not (55 <= x-last <= 95 and 320 <= y-x <= 450 and 32 <= z <= 128
                    and abs(top-z) <= 24):
                raise ValueError("platform out of range")
    return RoofLine(name, tuple(map(tuple, platforms)))


def courses():
    data = json.loads(DATA.read_bytes(), object_pairs_hook=unique)
    lines = tuple(map(validate, data))
    if len(lines) != 10 or len({r.name for r in lines}) != 10 or len({r.platforms for r in lines}) != 10:
        raise ValueError("expected ten distinct roof lines")
    return lines


def run(line, reverse=False, *, profile="public", rate=20, yaw_bias=0., policy=guide):
    if type(rate) is not int or rate not in (10, 15, 20, 30, 60):
        raise ValueError("invalid rate")
    if type(yaw_bias) not in (int, float) or not -180 <= yaw_bias <= 180:
        raise ValueError("invalid yaw")
    env = Parkour(physics=PROFILES[profile], trial=line.trial(reverse))
    obs = env.reset((180 if reverse else 0) + yaw_bias)
    events = Counter()
    total = 0.
    while True:
        obs, reward, done, info = env.step(policy(obs), ticks=HZ//rate)
        events.update(info["events"])
        total += reward
        if not isfinite(total):
            raise ValueError("non-finite reward")
        if done:
            s = env.env.state
            return {"route": line.name, "reverse": reverse, "profile": profile,
                    "rate": rate, "yaw_bias": yaw_bias, "end": s.end, "ticks": s.tick,
                    "gates": len(s.entries), "events": dict(events), "reward": round(total, 6)}


def benchmark(rates=(10, 20, 60)):
    result = {}
    lines = courses()
    for name in PROFILES:
        for rate in rates:
            runs = [run(line, reverse, profile=name, rate=rate)
                    for line in lines for reverse in (False, True)]
            result[f"{name}/{rate}"] = {
                "outcomes": dict(Counter(r["end"] for r in runs)),
                "total_gates": sum(r["gates"] for r in runs),
                "first_failure": next((r for r in runs if r["end"] != "finish"), None)}
    return result


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))
