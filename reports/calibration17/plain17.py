"""Adjacent non-wall controls. Does the callback interval explain neutral slide decay?"""
from diagnose17 import HERE, arena, decay
from statistics import mean, median
import csv
import math


def read():
    with (HERE/"plain17.csv").open(encoding="utf8") as f:
        for source, group, *values in list(csv.reader(f))[1:]:
            v, pre, post, dt, gap, launch, low = map(float, values)
            if not (math.isfinite(launch) and 0 < dt < .5 and 0 < gap < .3 and
                    0 < v < 600 and 0 < pre < 600 and 0 < post < 600):
                raise ValueError("invalid window")
            expected = ("above" if v > 400 else "sprint" if
                        not low and 259 <= launch <= 261 and 259 <= v <= 261 else "regular")
            if group != expected:
                raise ValueError("group mismatch")
            yield source, group, v, pre, post, dt


def errors(c, row):
    source, group, v, pre, post, dt = row
    flat = c["flat_slide"]
    entry = min(v+flat["boost"], flat["cap"]) if group == "sprint" else v
    predictions = [decay(c, entry, max(0., dt-i/c["brake_hz"])) for i in range(3)]
    return [abs(x-pre) for x in predictions]


def main():
    c = arena().cfg
    rows = list(read())
    for group in ("regular", "sprint", "above", "all"):
        batch = [r for r in rows if group == "all" or r[1] == group]
        sources = {r[0] for r in batch}
        print(group, len(batch), "sources", len(sources),
              "air max diff", round(max(abs(r[3]-r[4]) for r in batch), 4))
        cols = list(zip(*(errors(c, r) for r in batch)))
        for i, values in enumerate(cols):
            macro = mean(mean(v for r, v in zip(batch, values) if r[0] == s) for s in sources)
            print(i, "MAE median max source_mean under1",
                  *(round(x, 4) for x in (mean(values), median(values), max(values), macro)),
                  sum(v < 1 for v in values))
        print("improved", sum(x > y for x, y in zip(cols[0], cols[1])),
              "regressed", sum(x < y for x, y in zip(cols[0], cols[1])))


if __name__ == "__main__":
    main()
