"""Offline parser for one PP_CLIENT_PROBE_V2 summary line.

No game access, no file writing, no source-state inference. The parser requires
one complete ASCII/CRLF summary line with the expected round marker, validates
counts and raw local Time values without converting units or computing rates,
and rejects old rounds, duplicates, truncation, field-count conflicts and fake
success after failure. Client and server clocks/records are never merged.
"""
import argparse
import json
import math
import re
import sys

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
    "entity_invalid",
    "identity_changed",
    "context_changed",
    "map_changed",
    "movement",
    "clock_rollback",
    "clock_stalled",
    "formal_budget",
    "destroyed",
}
FORMAL_REASONS = {
    "entity_invalid",
    "identity_changed",
    "context_changed",
    "map_changed",
    "movement",
    "clock_rollback",
    "clock_stalled",
    "formal_budget",
}
WAIT_FAILURE_REASONS = {"map_mismatch", "wait_budget"}
FIELDS = {
    "source", "reason", "wait_wakes", "wait_resets", "wait_stable",
    "formal_wakes", "formal_reads", "intervals", "positive_intervals",
    "zero_intervals", "pos_reads", "vel_reads", "grounded_reads",
    "time_reads", "grounded_true", "zero_run_max", "time_first",
    "time_last", "dt_min", "dt_max",
}
INT_FIELDS = (
    "wait_wakes", "wait_resets", "wait_stable", "formal_wakes",
    "formal_reads", "intervals", "positive_intervals", "zero_intervals",
    "pos_reads", "vel_reads", "grounded_reads", "time_reads",
    "grounded_true", "zero_run_max",
)
FLOAT_FIELDS = ("time_first", "time_last", "dt_min", "dt_max")
ROUND_RE = re.compile(r"\A[0-9a-f]{32}\Z")
INT_RE = re.compile(r"\A(?:0|[1-9][0-9]{0,8})\Z")
FLOAT_RE = re.compile(r"\A(?:0|[1-9][0-9]{0,11})\.[0-9]{6}\Z")
PREFIX = "PP_CLIENT_PROBE_V2 "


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


def _check_span(fields, positive, zero):
    # Work in printed millionths of a raw unit, not wall-clock microseconds.
    first, last, low, high = (int(fields[k].replace(".", "")) for k in FLOAT_FIELDS)
    span = last - first
    if span < 0 or high < low or (zero and low):
        raise ValueError("inconsistent raw time bounds")
    if not positive:
        if span or high:
            raise ValueError("time advanced without positive intervals")
        return
    if not span or not high:
        raise ValueError("positive intervals without measurable time")
    if positive == 1 and not zero and low != high:
        raise ValueError("different extrema for a single interval")

    # The maximum was attained. With no zero intervals the minimum must
    # also occur among the positives, otherwise it came from a zero.
    lower = high + (positive - 1) * low
    upper = positive * high if zero else low + (positive - 1) * high
    # Each printed endpoint or interval may round by half a last place.
    # Allow for single-precision subtraction inside the script as well.
    tolerance = (positive + 2) / 2 + span * 2**-23
    if not lower - tolerance <= span <= upper + tolerance:
        raise ValueError("raw span incompatible with interval extrema")


def parse_summary(raw, expected_round):
    """Validate one extracted summary line and return desensitized fields."""
    if not isinstance(expected_round, str) or not ROUND_RE.fullmatch(expected_round):
        raise ValueError("invalid expected round")
    line = _decode(raw)
    if line != line.strip() or not line.isprintable():
        raise ValueError("invalid summary line")
    parts = line.split(" ")
    if any(not part for part in parts) or len(parts) < 3:
        raise ValueError("malformed summary")
    if parts[0] + " " != PREFIX:
        raise ValueError("missing current summary marker")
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
    floats = {}
    for key in FLOAT_FIELDS:
        if not FLOAT_RE.fullmatch(fields[key]):
            raise ValueError("invalid raw time field")
        floats[key] = float(fields[key])
        if not math.isfinite(floats[key]) or floats[key] < 0:
            raise ValueError("invalid raw time field")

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
    # A waiting failure consumes its final wake before evaluating the player.
    checked = wait_wakes - int(reason in WAIT_FAILURE_REASONS)
    if wait_stable > STABLE_READS or wait_resets + wait_stable > checked:
        raise ValueError("inconsistent wait counts")
    if reason in WAIT_FAILURE_REASONS and wait_stable == STABLE_READS:
        raise ValueError("waiting failure after entering formal phase")
    if formal_reads > TARGET_READS or formal_wakes < formal_reads:
        raise ValueError("inconsistent formal counts")
    # Context failures and rollback stop before accepting the last wake.
    # The stall check runs after accepting it. The budget is a separate
    # defensive abort, never evidence of a complete segment.
    if reason != "formal_budget":
        rejected_wake = reason in FORMAL_REASONS and reason != "clock_stalled"
        if formal_wakes != formal_reads + int(rejected_wake):
            raise ValueError("wake count inconsistent with stop reason")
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
        if zero_max != STALL_ZERO_LIMIT or zero < STALL_ZERO_LIMIT or formal_reads < STALL_ZERO_LIMIT + 1:
            raise ValueError("inconsistent stall stop")
        if zero > STALL_ZERO_LIMIT + positive * (STALL_ZERO_LIMIT - 1):
            raise ValueError("stall should have stopped earlier")
    elif zero_max >= STALL_ZERO_LIMIT:
        raise ValueError("sustained stall not stopped")
    elif zero > (positive + 1) * zero_max:
        raise ValueError("impossible distribution of zero intervals")
    if reason == "complete":
        if (wait_stable != STABLE_READS or formal_wakes != TARGET_READS
                or formal_reads != TARGET_READS or intervals != TARGET_READS - 1):
            raise ValueError("fake or inconsistent completion")
    else:
        if reason in WAIT_FAILURE_REASONS:
            if formal_wakes or formal_reads:
                raise ValueError("wait failure has formal reads")
        if reason in FORMAL_REASONS or formal_wakes > 0:
            if wait_stable != STABLE_READS:
                raise ValueError("formal phase without stable wait")
        if reason == "clock_rollback" and formal_reads < 1:
            raise ValueError("rollback without prior read")
        if reason != "clock_stalled" and formal_reads >= TARGET_READS:
            raise ValueError("failure cannot claim full target")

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
        parser.exit(2, "client probe check failed: " + str(exc) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
