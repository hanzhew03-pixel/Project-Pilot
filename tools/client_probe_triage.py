"""Offline V3 triage. No log discovery, no live control, no inferred state or Hz.

Pass complete, matched run files and a trusted round identifier. The existing
extractor alone judges V3 validity. A missing diagnostic never grants success.
"""
import re
from datetime import datetime

from .client_probe_log_extract import extract_summary, _decode_lines
from .probe_diagnostics import analyze

STAMP = re.compile(r"\[(\d{4}-\d{2}-\d{2})\] \[(\d{2}:\d{2}:\d{2})\] (.*)")
CLIENT = "[SCRIPT CL] [info] "
BOOT = '[NORTHSTAR] [info] Running custom CLIENT script callback "PP_ClientProbe_Init"'
INTRO = {"[SCRIPT SV] [info] started intro!", "[SCRIPT SV] [info] starting dropship intro!"}
DIAG = "PP_GATE_NUM_"
NUMBER = re.compile(r"PP_GATE_NUM_V1 ([a-f0-9]{32}) (-?(?:0|[1-9][0-9]{0,9}))")


def _stamp(line):
    match = STAMP.fullmatch(line)
    if not match:
        raise ValueError("missing diagnostic timestamp")
    try:
        return datetime.strptime(match[1] + " " + match[2], "%Y-%m-%d %H:%M:%S"), match[3]
    except ValueError:
        raise ValueError("invalid diagnostic timestamp") from None


def triage(client, server, expected_round):
    """Use same-run logs only. Caller checks pairing, including server origin."""
    summary = extract_summary(client, expected_round)
    client_lines = _decode_lines(client)
    server_lines = _decode_lines(server) if server is not None else []
    events = []
    closed = False
    if "".join(client_lines).count(DIAG) != sum(x.count(DIAG) for x in client_lines):
        raise ValueError("split diagnostic")
    for line in client_lines:
        if "PP_CLIENT_PROBE_" in line:
            stamp, body = _stamp(line)
            if not body.startswith(CLIENT + "PP_CLIENT_PROBE_V3 ") or DIAG in line:
                raise ValueError("invalid terminal source")
            events.append(("terminal", stamp, None))
            closed = True
        elif DIAG in line:
            stamp, body = _stamp(line)
            m = NUMBER.fullmatch(body[len(CLIENT):]) if body.startswith(CLIENT) else None
            if closed or not m or m[1] != expected_round or m[2] == "-0":
                raise ValueError("invalid diagnostic")
            events.append(("state", stamp, int(m[2])))
        elif line.endswith(BOOT):
            stamp, body = _stamp(line)
            if body != BOOT or closed or events:
                raise ValueError("invalid initialization")
            events.append(("boot", stamp, None))
    for line in server_lines:
        if DIAG in line or "PP_CLIENT_PROBE_" in line:
            raise ValueError("unexpected client record in server log")
        if line.endswith(tuple(INTRO)):
            stamp, body = _stamp(line)
            if body not in INTRO:
                raise ValueError("invalid intro source")
            events.append(("intro", stamp, None))
    midnight = min(t for _, t, _ in events).replace(hour=0, minute=0, second=0)
    return analyze(summary, [(k, int((t - midnight).total_seconds()), v) for k, t, v in events])
