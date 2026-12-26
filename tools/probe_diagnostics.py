"""Pure offline counts and clock deltas for validated, anonymized events."""

_TAGS = ("terminal", "intro", "boot", "state")
_KINDS = ("early_unknown", "later_unknown", "has_reads", "other_empty")
_INTRO_BUCKETS = ("missing", "negative", "zero", "positive")

_DAY_LAST_SECOND = 172799
_EVENT_LIMIT = 4096
_MIN_STATE_CODE = -2147483648
_MAX_STATE_CODE = 2147483647


def _is_int(value):
    return type(value) is int


def _is_second(value):
    return _is_int(value) and 0 <= value <= _DAY_LAST_SECOND


def _is_state_code(value):
    return (
        _is_int(value)
        and _MIN_STATE_CODE <= value <= _MAX_STATE_CODE
    )


def _is_intro_delta(value):
    return (
        _is_int(value)
        and -_DAY_LAST_SECOND <= value <= _DAY_LAST_SECOND
    )


def _is_reason(value):
    return (
        type(value) is str
        and bool(value)
        and all(char == "_" or "a" <= char <= "z" for char in value)
    )


def _intro_bucket_for_delta(delta):
    if delta is None:
        return "missing"
    if delta < 0:
        return "negative"
    if delta == 0:
        return "zero"
    return "positive"


def analyze(summary, events):
    if type(summary) is not dict:
        raise ValueError("invalid summary")

    try:
        reason = summary["reason"]
        wait_wakes = summary["wait_wakes"]
        formal_reads = summary["formal_reads"]
        saw_prematch = summary["saw_prematch"]
        saw_playing = summary["saw_playing"]
    except KeyError:
        raise ValueError("invalid summary") from None

    if (
        not _is_reason(reason)
        or not _is_int(wait_wakes)
        or wait_wakes < 0
        or not _is_int(formal_reads)
        or formal_reads < 0
        or not _is_int(saw_prematch)
        or saw_prematch not in (0, 1)
        or not _is_int(saw_playing)
        or saw_playing not in (0, 1)
    ):
        raise ValueError("invalid summary")

    if type(events) is not list or len(events) > _EVENT_LIMIT:
        raise ValueError("invalid events")

    terminal_count = 0
    terminal_second = None
    boot_second = None
    state_second = None
    state_code = None
    earliest_intro_second = None

    for event in events:
        if type(event) is not tuple or len(event) != 3:
            raise ValueError("invalid events")

        tag, second, value = event

        if type(tag) is not str or tag not in _TAGS or not _is_second(second):
            raise ValueError("invalid events")

        if tag == "terminal":
            if value is not None:
                raise ValueError("invalid events")
            terminal_count += 1
            terminal_second = second

        elif tag == "boot":
            if value is not None or boot_second is not None:
                raise ValueError("invalid events")
            boot_second = second

        elif tag == "intro":
            if value is not None:
                raise ValueError("invalid events")
            if (
                earliest_intro_second is None
                or second < earliest_intro_second
            ):
                earliest_intro_second = second

        elif tag == "state":
            if (
                reason != "unknown_state"
                or state_second is not None
                or not _is_state_code(value)
            ):
                raise ValueError("invalid events")
            state_second = second
            state_code = value

    if terminal_count != 1:
        raise ValueError("invalid events")

    if boot_second is not None and boot_second > terminal_second:
        raise ValueError("invalid events")

    if state_second is not None and state_second > terminal_second:
        raise ValueError("invalid events")

    if reason == "unknown_state":
        if (
            wait_wakes == 1
            and formal_reads == 0
            and saw_prematch == 0
            and saw_playing == 0
        ):
            kind = "early_unknown"
        else:
            kind = "later_unknown"
    elif formal_reads > 0:
        kind = "has_reads"
    else:
        kind = "other_empty"

    boot_delta_s = (
        None if boot_second is None else terminal_second - boot_second
    )
    # Intro uses another clock; only direct subtraction is meaningful.
    intro_delta_s = (
        None
        if earliest_intro_second is None
        else earliest_intro_second - terminal_second
    )

    return {
        "kind": kind,
        "reads": formal_reads,
        "state_code": state_code,
        "boot_delta_s": boot_delta_s,
        "intro_delta_s": intro_delta_s,
        "intro_bucket": _intro_bucket_for_delta(intro_delta_s),
    }


def _kind_matches_values(kind, reads, state_code):
    if kind == "early_unknown":
        return reads == 0
    if kind == "later_unknown":
        return True
    if kind == "has_reads":
        return reads > 0 and state_code is None
    return reads == 0 and state_code is None


def _validate_row(row):
    if type(row) is not dict or len(row) != 6:
        raise ValueError("invalid row")

    try:
        kind = row["kind"]
        reads = row["reads"]
        state_code = row["state_code"]
        boot_delta_s = row["boot_delta_s"]
        intro_delta_s = row["intro_delta_s"]
        intro_bucket = row["intro_bucket"]
    except KeyError:
        raise ValueError("invalid row") from None

    if type(kind) is not str or kind not in _KINDS:
        raise ValueError("invalid row")

    if not _is_int(reads) or reads < 0:
        raise ValueError("invalid row")

    if state_code is not None and not _is_state_code(state_code):
        raise ValueError("invalid row")

    if boot_delta_s is not None and not _is_second(boot_delta_s):
        raise ValueError("invalid row")

    if intro_delta_s is not None and not _is_intro_delta(intro_delta_s):
        raise ValueError("invalid row")

    # Boot <= terminal. For a later intro, both spans must fit one window.
    if (boot_delta_s is not None and intro_delta_s is not None
            and boot_delta_s + intro_delta_s > _DAY_LAST_SECOND):
        raise ValueError("invalid row")

    if (
        type(intro_bucket) is not str
        or intro_bucket not in _INTRO_BUCKETS
    ):
        raise ValueError("invalid row")

    if intro_bucket != _intro_bucket_for_delta(intro_delta_s):
        raise ValueError("invalid row")

    if not _kind_matches_values(kind, reads, state_code):
        raise ValueError("invalid row")

    return kind, reads, state_code, intro_bucket


def aggregate(rows):
    if type(rows) is not list:
        raise ValueError("invalid rows")

    kind_counts = {kind: 0 for kind in _KINDS}
    intro_bucket_counts = {bucket: 0 for bucket in _INTRO_BUCKETS}
    read_sum = 0
    known_states = 0

    for row in rows:
        kind, reads, state_code, intro_bucket = _validate_row(row)
        kind_counts[kind] += 1
        intro_bucket_counts[intro_bucket] += 1
        read_sum += reads
        if state_code is not None:
            known_states += 1

    return {
        "total": len(rows),
        "read_sum": read_sum,
        "kinds": kind_counts,
        "intro_buckets": intro_bucket_counts,
        "known_states": known_states,
    }
