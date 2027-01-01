"""Replay one excluded source at a time. Keep frozen event extraction unchanged."""
from pathlib import Path
import sys
from trial17 import enable
from diagnose17 import HERE
sys.path.insert(0, str(HERE.parent/"calibration16"))
from rejump16 import l, boundaries, expected, verified_sources


def main(path):
    run = "dryrun_v2_s"
    [(count, data)] = verified_sources([(path, expected("stim"), run)])
    trials = l.parse_m90_log("PP_M90 "+" ".join(p) for p in data)
    geo = l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT)
    for label in ("baseline", "trial"):
        e = l.Arena(geo, l.DEFAULT_CANDIDATE_CONFIG)
        if label == "trial":
            enable(e)
        for tid, slot in expected("stim"):
            v = trials[run, tid]
            traces = l.slice_and_replay_stim_trial(e, v["frames"], v["events"], with_stim=slot=="stim_yes")
            for i, samples in enumerate(traces):
                try:
                    pre, post, loss, gap = boundaries(samples, i == 1)
                    print(label, slot, ("game", "sim")[i], *(round(x, 4) for x in (pre, post, loss, gap)))
                except ValueError as err:
                    print(label, slot, ("game", "sim")[i], "invalid", str(err))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
