"""One-step entry audit. Use observed duration only to test the equations."""
import csv
from math import isfinite
from statistics import mean
from pathlib import Path


def predict(vz, dt, low, rule, gravity=600., impulse=250.):
    if not (isfinite(vz) and 0 < dt <= .011 and low in (0, 1)):
        raise ValueError("entry sample")
    if rule == "ballistic":
        return vz-gravity*dt
    if rule not in ("fall", "low", "either"):
        raise ValueError("rule")
    if (rule != "low" and vz < 0) or (rule != "fall" and low):
        return min(impulse, vz-gravity*dt/2+impulse)
    return vz-gravity*dt


def read():
    with Path(__file__).with_name("entry17.csv").open() as f:
        for row in csv.DictReader(f):
            r = {k: float(v) for k, v in row.items()}
            if not all(isfinite(v) for v in r.values()):
                raise ValueError("nonfinite")
            yield r


def eligible(row):
    return 5 <= row["ms"] <= 9 and abs(row["tangent_change"]) < .1


def main():
    data = list(read())
    one = list(filter(eligible, data))
    print("selected", len(one), "unresolved", [int(r["case"]) for r in data if not eligible(r)])
    print("max vertical position residual", max(abs(r["ballistic_residual"]) for r in one))
    for group in ("fall", "low rise", "rise"):
        cohort = [r for r in one if ("fall" if r["vz"] < 0 else
                  "low rise" if r["low"] else "rise") == group]
        print(group, len(cohort))
        for rule in ("ballistic", "fall", "low", "either"):
            errs = [abs(predict(r["vz"], r["ms"]/1000, r["low"], rule)-r["next_vz"])
                    for r in cohort]
            print(rule, round(mean(errs), 5), round(max(errs), 5))


if __name__ == "__main__":
    main()
