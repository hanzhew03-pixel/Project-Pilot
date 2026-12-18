"""Offline parser for one PP_CLIENT_PROBE_V3 summary line.

V3 is the classic-dropship state-gated client draft. This parser is deliberately
separate from the V2 parser so old and new summaries cannot validate each other.
It never accesses the game. Counts and flags must satisfy the documented state
gate, wake-budget, zero-interval, raw-span and fail-stop consistency rules.
Raw Time() values are returned as `_raw` and never converted to wall-clock Hz.
"""
import argparse
import json
import math
import re
import sys

if __package__:
    from .client_probe_summary import _check_span
else:  # Direct invocation via python tools/client_probe_state_summary.py
    from client_probe_summary import _check_span

TARGET_READS = 201
STABLE_READS = 32
WAIT_WAKES_MAX = 4096
FORMAL_WAKES_MAX = 512
STALL_ZERO_LIMIT = 8
MAX_BYTES = 4096

REASONS = {
    "complete",
    "map_mismatch",
    "wait_budget",
    "unknown_state",
    "prematch_missing",
    "dropship_not_seen",
    "state_regressed",
    "opening_identity_changed",
    "reentered_prematch",
    "parent_invalid",
    "reboarded",
    "destroyed",
    "map_changed",
    "left_playing",
    "entity_invalid",
    "identity_changed",
    "context_changed",
    "movement",
    "clock_rollback",
    "clock_stalled",
    "formal_budget",
}
WAIT_ONLY_REASONS = {
    "map_mismatch", "wait_budget", "unknown_state", "prematch_missing",
    "dropship_not_seen", "state_regressed", "opening_identity_changed",
}
FORMAL_ONLY_REASONS = {
    "map_changed", "left_playing", "entity_invalid", "identity_changed",
    "context_changed", "movement", "clock_rollback", "clock_stalled",
    "formal_budget", "complete",
}
REJECTED_FORMAL_REASONS = {
    "map_changed", "left_playing", "entity_invalid", "identity_changed",
    "context_changed", "movement", "clock_rollback", "parent_invalid",
    "reboarded", "reentered_prematch",
}
FIELDS = {
    "source", "reason",
    "saw_prematch", "saw_dropship", "saw_playing", "saw_detached",
    "wait_wakes", "wait_resets", "wait_stable",
    "formal_wakes", "formal_reads", "intervals", "positive_intervals",
    "zero_intervals", "pos_reads", "vel_reads", "grounded_reads",
    "time_reads", "grounded_true", "zero_run_max", "time_first",
    "time_last", "dt_min", "dt_max",
}
FLAG_FIELDS = (
    "saw_prematch", "saw_dropship", "saw_playing", "saw_detached",
)
INT_FIELDS = FLAG_FIELDS + (
    "wait_wakes", "wait_resets", "wait_stable", "formal_wakes",
    "formal_reads", "intervals", "positive_intervals", "zero_intervals",
    "pos_reads", "vel_reads", "grounded_reads", "time_reads",
    "grounded_true", "zero_run_max",
)
FLOAT_FIELDS = ("time_first", "time_last", "dt_min", "dt_max")
ROUND_RE = re.compile(r"\A[0-9a-f]{32}\Z")
INT_RE = re.compile(r"\A(?:0|[1-9][0-9]{0,8})\Z")
FLOAT_RE = re.compile(r"\A(?:0|[1-9][0-9]{0,11})\.[0-9]{6}\Z")
PREFIX = "PP_CLIENT_PROBE_V3 "


def _decode(raw):
    if isinstance(raw, bytes):
        if len(raw) > MAX_BYTES:
            raise ValueError("oversized summary")
        data = raw.replace(b"\r\n", b"\n")
        if b"\r" in data or b"\x00" in data or not data.endswith(b"\n"):
            raise ValueError("truncated or malformed summary")
        try:
            text = data.decode("ascii")
        except UnicodeDecodeError:
            raise ValueError("invalid encoding")
    elif isinstance(raw, str):
        if "\r" in raw.replace("\r\n", "\n") or "\x00" in raw:
            raise ValueError("malformed summary")
        text = raw.replace("\r\n", "\n")
        if not text.endswith("\n"):
            raise ValueError("truncated summary")
        try:
            encoded = text.encode("ascii")
        except UnicodeEncodeError:
            raise ValueError("invalid encoding")
        if len(encoded) > MAX_BYTES:
            raise ValueError("oversized summary")
    else:
        raise ValueError("invalid summary input")
    if len(text[:-1].split("\n")) != 1:
        raise ValueError("expected exactly one summary line")
    return text[:-1]


def parse_summary(raw, expected_round):
    """Validate one extracted V3 summary line and return desensitized fields."""
    if not isinstance(expected_round, str) or not ROUND_RE.fullmatch(expected_round):
        raise ValueError("invalid expected round")
    line = _decode(raw)
    if line != line.strip() or not line.isprintable():
        raise ValueError("invalid summary line")
    parts = line.split(" ")
    if any(not part for part in parts) or len(parts) < 3:
        raise ValueError("malformed summary")
    if parts[0] + " " != PREFIX:
        raise ValueError("missing current V3 summary marker")
    round_id = parts[1]
    if not ROUND_RE.fullmatch(round_id) or round_id != expected_round:
        raise ValueError("summary round mismatch")
    fields = {}
    for token in parts[2:]:
        if token.count("=") != 1:
            raise ValueError("malformed field")
        key, value = token.split("=", 1)
        if key in fields:
            raise ValueError("duplicate field")
        fields[key] = value
    if set(fields) != FIELDS:
        raise ValueError("missing or extra fields")
    if fields["source"] != "client":
        raise ValueError("source mismatch")
    reason = fields["reason"]
    if reason not in REASONS:
        raise ValueError("unknown reason")
    ints = {}
    for key in INT_FIELDS:
        if not INT_RE.fullmatch(fields[key]):
            raise ValueError("invalid integer field")
        ints[key] = int(fields[key])
    for key in FLAG_FIELDS:
        if ints[key] not in (0, 1):
            raise ValueError("invalid evidence flag")
    floats = {}
    for key in FLOAT_FIELDS:
        if not FLOAT_RE.fullmatch(fields[key]):
            raise ValueError("invalid raw time field")
        floats[key] = float(fields[key])
        if not math.isfinite(floats[key]) or floats[key] < 0:
            raise ValueError("invalid raw time field")

    prematch = ints["saw_prematch"]
    dropship = ints["saw_dropship"]
    playing = ints["saw_playing"]
    detached = ints["saw_detached"]
    if dropship > prematch or playing > dropship or detached > playing:
        raise ValueError("inconsistent evidence flags")

    wait_wakes = ints["wait_wakes"]
    wait_resets = ints["wait_resets"]
    wait_stable = ints["wait_stable"]
    formal_wakes = ints["formal_wakes"]
    formal_reads = ints["formal_reads"]
    intervals = ints["intervals"]
    positive = ints["positive_intervals"]
    zero = ints["zero_intervals"]
    zero_max = ints["zero_run_max"]

    if reason == "wait_budget":
        if wait_wakes != WAIT_WAKES_MAX + 1:
            raise ValueError("inconsistent wait budget")
    elif wait_wakes > WAIT_WAKES_MAX:
        raise ValueError("wait wake bound exceeded")
    if reason == "formal_budget":
        if formal_wakes != FORMAL_WAKES_MAX + 1:
            raise ValueError("inconsistent formal budget")
    elif formal_wakes > FORMAL_WAKES_MAX:
        raise ValueError("formal wake bound exceeded")
    # Prematch and Playing are mutually exclusive on a given wake.
    # No reset or stable read can occur during Prematch.
    if wait_wakes < prematch + max(playing, wait_stable + wait_resets):
        raise ValueError("not enough wakes for state sequence")
    if reason == "opening_identity_changed" and not dropship:
        raise ValueError("no onboard player to compare")
    if wait_stable > STABLE_READS or wait_stable > wait_wakes:
        raise ValueError("inconsistent wait stable count")
    if wait_resets > wait_wakes or wait_resets + wait_stable > wait_wakes:
        raise ValueError("inconsistent wait reset counts")
    if wait_stable > 0 and detached != 1:
        raise ValueError("stable wait without detached player evidence")
    if formal_reads > TARGET_READS or formal_wakes < formal_reads:
        raise ValueError("inconsistent formal counts")
    if formal_reads == 0:
        if intervals or positive or zero or zero_max:
            raise ValueError("intervals without formal reads")
    else:
        if intervals != formal_reads - 1:
            raise ValueError("interval count mismatch")
        if positive + zero != intervals:
            raise ValueError("interval split mismatch")
    if any(ints[key] != formal_reads for key in
           ("pos_reads", "vel_reads", "grounded_reads", "time_reads",
            "grounded_true")):
        raise ValueError("field count conflict")
    if zero > intervals or zero_max > zero:
        raise ValueError("invalid zero counts")
    if (zero == 0 and zero_max != 0) or (zero > 0 and zero_max < 1):
        raise ValueError("inconsistent zero run maximum")
    if reason == "clock_stalled":
        if (zero_max != STALL_ZERO_LIMIT or zero < STALL_ZERO_LIMIT
                or formal_reads < STALL_ZERO_LIMIT + 1):
            raise ValueError("inconsistent stall stop")
        if zero > STALL_ZERO_LIMIT + positive * (STALL_ZERO_LIMIT - 1):
            raise ValueError("stall should have stopped earlier")
    elif zero_max >= STALL_ZERO_LIMIT:
        raise ValueError("sustained stall not stopped")
    elif zero > (positive + 1) * zero_max:
        raise ValueError("impossible distribution of zero intervals")

    formal_active = formal_wakes > 0 or formal_reads > 0
    if reason in WAIT_ONLY_REASONS and formal_active:
        raise ValueError("wait-only reason has formal reads")
    if reason in FORMAL_ONLY_REASONS and not formal_active:
        raise ValueError("formal reason without formal wake")
    if (formal_active or reason in FORMAL_ONLY_REASONS) and (
            wait_stable != STABLE_READS or detached != 1):
        raise ValueError("formal phase without complete wait evidence")
    if formal_wakes == 0 and formal_reads == 0 and reason != "destroyed":
        if reason in FORMAL_ONLY_REASONS or wait_stable >= STABLE_READS:
            raise ValueError("invalid wait-phase termination")
        if wait_wakes == 0 or wait_resets + wait_stable > wait_wakes - 1:
            raise ValueError("wait failure consumed no final wake")

    if reason == "complete":
        if (formal_wakes != TARGET_READS or formal_reads != TARGET_READS
                or intervals != TARGET_READS - 1 or wait_stable != STABLE_READS):
            raise ValueError("fake or inconsistent completion")
    elif formal_active:
        if reason == "clock_stalled":
            if formal_wakes != formal_reads:
                raise ValueError("stall wake count mismatch")
        elif reason == "destroyed":
            if formal_wakes != formal_reads or formal_reads >= TARGET_READS:
                raise ValueError("destroyed formal count mismatch")
        elif reason == "formal_budget":
            if formal_wakes != FORMAL_WAKES_MAX + 1 or formal_reads >= TARGET_READS:
                raise ValueError("formal budget mismatch")
        elif reason in REJECTED_FORMAL_REASONS:
            if formal_wakes != formal_reads + 1 or formal_reads >= TARGET_READS:
                raise ValueError("rejected formal wake count mismatch")
            if reason == "clock_rollback" and formal_reads < 1:
                raise ValueError("rollback without prior read")
        else:
            raise ValueError("unexpected formal termination")
    else:
        if formal_wakes or formal_reads or intervals or positive or zero:
            raise ValueError("formal counters in wait phase")

    if prematch == 0 and (dropship or playing or detached):
        raise ValueError("evidence without Prematch")
    if reason == "prematch_missing":
        if prematch or dropship or playing or detached or formal_active or wait_stable:
            raise ValueError("inconsistent prematch_missing")
    elif reason == "dropship_not_seen":
        if prematch != 1 or dropship or playing or detached or formal_active or wait_stable:
            raise ValueError("inconsistent dropship_not_seen")
    elif reason == "state_regressed":
        if prematch != 1:
            raise ValueError("inconsistent state_regressed")
    elif reason == "reentered_prematch":
        if prematch != 1 or playing != 1:
            raise ValueError("inconsistent reentered_prematch")
    elif reason == "reboarded":
        if not (prematch and dropship and playing and detached):
            raise ValueError("inconsistent reboarded")
    elif reason == "parent_invalid":
        if prematch != 1:
            raise ValueError("inconsistent parent_invalid")

    if formal_reads == 0:
        if any(floats[key] != 0.0 for key in FLOAT_FIELDS):
            raise ValueError("nonzero raw time without formal reads")
    elif intervals == 0:
        if floats["time_first"] != floats["time_last"]:
            raise ValueError("single read time mismatch")
        if floats["dt_min"] != 0.0 or floats["dt_max"] != 0.0:
            raise ValueError("interval stats without intervals")
    else:
        _check_span(fields, positive, zero)

    result = {
        "source": "client",
        "reason": reason,
        "complete": reason == "complete",
    }
    for key in INT_FIELDS:
        result[key] = ints[key]
    for key in FLOAT_FIELDS:
        result[key + "_raw"] = floats[key]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", metavar="ROUND", required=True)
    args = parser.parse_args(argv)
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    try:
        result = parse_summary(raw, args.check)
    except ValueError as exc:
        parser.exit(2, "client probe V3 check failed: " + str(exc) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
