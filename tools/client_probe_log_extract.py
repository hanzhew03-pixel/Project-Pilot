"""Extract one current-round V3 summary from a synthetic complete-line log.

This tool is offline and reads only caller-provided bytes/text (or stdin in the
CLI); it never opens a game log path. No real client log format is known, so
the synthetic log must be complete newline-terminated ASCII with no NUL/lone CR.
Every complete line is scanned; the last line is not assumed to be the record.
Lines without a protocol marker are ignored. Any V2 marker, other-round V3
marker, malformed/split protocol marker, or more than one current-round V3
line is rejected. The single extracted line is then validated by the V3 parser.
Parser output stays desensitized and raw-time only.
"""
import argparse
import json
import re
import sys

if __package__:
    from .client_probe_state_summary import parse_summary
else:  # Direct invocation via python tools/client_probe_log_extract.py
    from client_probe_state_summary import parse_summary

MAX_BYTES = 1_048_576
TOKEN = "PP_CLIENT_PROBE_"
V3_PREFIX = "PP_CLIENT_PROBE_V3 "
V2_PREFIX = "PP_CLIENT_PROBE_V2 "
ROUND_RE = re.compile(r"\A[0-9a-f]{32}\Z")


def _decode_lines(raw):
    if isinstance(raw, bytes):
        if len(raw) > MAX_BYTES:
            raise ValueError("oversized log")
        data = raw.replace(b"\r\n", b"\n")
        if b"\r" in data or b"\x00" in data or not data.endswith(b"\n"):
            raise ValueError("truncated or malformed log")
        try:
            text = data.decode("ascii")
        except UnicodeDecodeError:
            raise ValueError("invalid encoding")
    elif isinstance(raw, str):
        if len(raw.encode("utf-8", "surrogatepass")) > MAX_BYTES:
            raise ValueError("oversized log")
        if "\r" in raw.replace("\r\n", "\n") or "\x00" in raw:
            raise ValueError("malformed log")
        text = raw.replace("\r\n", "\n")
        if not text.endswith("\n"):
            raise ValueError("truncated log")
        try:
            text.encode("ascii")
        except UnicodeEncodeError:
            raise ValueError("invalid encoding")
    else:
        raise ValueError("invalid log input")
    return text[:-1].split("\n")


def extract_summary(raw, expected_round):
    """Scan a synthetic log, require one current V3 summary, and parse it."""
    if not isinstance(expected_round, str) or not ROUND_RE.fullmatch(expected_round):
        raise ValueError("invalid expected round")
    lines = _decode_lines(raw)
    candidates = []
    for line in lines:
        count = line.count(TOKEN)
        if count == 0:
            continue
        if count > 1:
            raise ValueError("multiple protocol markers on one line")
        suffix = line[line.index(TOKEN):]
        if suffix.startswith(V2_PREFIX):
            raise ValueError("other protocol or round marker present")
        if not suffix.startswith(V3_PREFIX):
            raise ValueError("malformed or split protocol marker")
        rest = suffix[len(V3_PREFIX):]
        parts = rest.split(" ", 1)
        if not parts or not parts[0]:
            raise ValueError("incomplete protocol marker")
        round_id = parts[0]
        if not ROUND_RE.fullmatch(round_id):
            raise ValueError("malformed or split protocol marker")
        if round_id != expected_round:
            raise ValueError("other round marker present")
        candidates.append(suffix)
    if not candidates:
        raise ValueError("missing current round V3 summary")
    if len(candidates) > 1:
        raise ValueError("multiple current V3 summaries (duplicate or failure then success)")
    # A wrapped failure can otherwise disappear as noise beside a valid line.
    # Never parse joined lines. Use the join only to detect extra markers.
    if "".join(lines).count(TOKEN) != 1:
        raise ValueError("split protocol marker")
    return parse_summary(candidates[0] + "\n", expected_round)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", metavar="ROUND", required=True)
    args = parser.parse_args(argv)
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    try:
        result = extract_summary(raw, args.check)
    except ValueError as exc:
        parser.exit(2, "client probe log check failed: " + str(exc) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
