"""Offline staging and aggregate-only validation. Never launches or deploys."""
import argparse
import hashlib
import json
import re
import secrets
import sys
import tempfile
from pathlib import Path

from tools.stage_jump_probe import ROOT, SOURCE, SCRIPT

DRAFT = ROOT / "northstar/drafts/pp_cadence.gnut.txt"
ORDER = "ABCCBA"


def render(batch):
    if not re.fullmatch("[0-9a-f]{32}", batch):
        raise ValueError("bad batch")
    script = DRAFT.read_text(encoding="utf-8")
    if script.count("__BATCH__") != 1:
        raise ValueError("bad template")
    script = script.replace("__BATCH__", batch)
    source = json.loads((SOURCE / "mod.json").read_text(encoding="utf-8"))
    if source["Scripts"] != [{"Path": SCRIPT.name, "RunOn": "SERVER && MP",
                              "ServerCallback": {"After": "PP_Live_Init",
                                                 "Destroy": "PP_Live_Destroy"}}]:
        raise ValueError("unexpected entry point")
    manifest = {"Name": SOURCE.name, "Description": "One-shot private cadence check",
                "Version": "0.1.1", "LoadPriority": 100, "Scripts": source["Scripts"]}
    return {SCRIPT: script.encode("utf-8"),
            Path("mod.json"): json.dumps(manifest, indent=2).encode("utf-8")}


def stage(*, renderer=render):
    batch = secrets.token_hex(16)
    files = renderer(batch)
    folder = ROOT / "logs"
    folder.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="cadence_", dir=folder)) / SOURCE.name
    hashes = {}
    for path, data in files.items():
        (dest / path).parent.mkdir(parents=True, exist_ok=True)
        with (dest / path).open("xb") as stream:
            stream.write(data)
        hashes[path.name] = hashlib.sha256(data).hexdigest()
    return dict(batch=batch, folder=str(dest.relative_to(ROOT)), sha256=hashes)


def summarize(lines, batch, *, window=6):
    """Read one fresh server stream. Ignore unrelated lines without echoing them."""
    if not re.fullmatch("[0-9a-f]{32}", batch):
        raise ValueError("bad batch")
    marker = "PP_CAD1 " + batch + " "
    windows = []
    started = ready = done = False
    for line in lines:
        if marker not in line:
            continue
        body = line.partition(marker)[2].strip()
        if body == "START" and not started:
            started = True
            continue
        if body == "READY" and started and not ready:
            ready = True
            continue
        if not ready or done or body.startswith("STOP"):
            raise ValueError("aborted or unordered run")
        if body == "DONE" and len(windows) == len(ORDER):
            done = True
            continue
        match = re.fullmatch(r"WIN ([0-5]) ([0-9]\.[0-9]{6})" + r" ([0-9]{1,4})" * 5
                             + r" (0\.[0-9]{6})", body)
        if not match:
            raise ValueError("malformed or incomplete run")
        index, span, wakes, generated, distinct, fast, band, longest = match.groups()
        i = int(index)
        span, longest = float(span), float(longest)
        wakes, generated, distinct, fast, band = map(int, (wakes, generated, distinct, fast, band))
        slow = distinct - fast - band
        if not (i == len(windows) and window <= span <= window + 0.25 and 0 < longest <= 0.25
                and 0 < distinct <= generated == wakes <= 2048 and slow >= 0
                and distinct * (longest + 0.000001) >= span
                and 0.012 * band + 0.021 * slow <= span + 0.000001
                and span <= 0.012 * fast + 0.021 * band + 0.25 * slow + 0.000001
                and (not slow or longest >= 0.021)
                and (slow or longest <= 0.021)):
            raise ValueError("inconsistent timing or counts")
        windows.append(dict(phase=i, mode=ORDER[i], span=span, wakes=wakes, generated=generated,
                            distinct=distinct, zero=wakes-distinct, fast=fast, band=band, slow=slow,
                            max_ms=round(longest*1000, 3), wake_rate=round(wakes/span, 4),
                            distinct_rate=round(distinct/span, 4)))
    if not done:
        raise ValueError("missing completion")
    rates = {}
    for mode in "ABC":
        pair = [w for w in windows if w["mode"] == mode]
        rates[mode] = round(sum(w["distinct"] for w in pair) / sum(w["span"] for w in pair), 4)
    return dict(windows=windows, distinct_per_game_time_unit=rates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--stage", action="store_true")
    action.add_argument("--check", metavar="BATCH")
    args = parser.parse_args()
    try:
        data = stage() if args.stage else summarize(sys.stdin, args.check)
    except (ValueError, OSError) as exc:
        parser.exit(2, "cadence check failed: " + (str(exc) if type(exc) is ValueError else "I/O or encoding") + "\n")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
