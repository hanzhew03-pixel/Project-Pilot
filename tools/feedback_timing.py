"""Independent synthetic ring-file feedback timing observation.

One writer and one reader in a fresh temporary directory. Uses only local
monotonic timestamps (time.perf_counter_ns) and synthetic records. Never reads
game logs, sends input, or changes the 250 ms safety threshold.
"""
import argparse
import json
import math
from statistics import median
import tempfile
import threading
import time

VERSION = "1.0.0"
RING_LINES = 32
POLL_NS = 5_000_000
TIMEOUT_NS = 250_000_000
PROD_INTERVALS_NS = (100_000_000, 116_667_000)
CONTROL_INTERVAL_NS = 16_667_000
WINDOW_NS = 360_000_000
INJECT_AFTER = 12

BASE_SCENARIOS = (
    ("prod_alt_each", "prod_alt", 1, 37, None),
    ("prod_alt_six", "prod_alt", 6, 37, None),
    ("control_each", "control", 1, 240, None),
    ("control_six", "control", 6, 241, None),
    ("fault_producer_pause", "prod_alt", 1, 37, "producer_pause"),
    ("fault_write_interrupted", "prod_alt", 1, 37, "write_interrupted"),
    ("fault_reader_pause", "prod_alt", 1, 37, "reader_pause"),
    ("fault_batch_merge", "prod_alt", 1, 37, "batch_merge"),
)


def render_ring(rows):
    """Render at most 32 synthetic rows as newline-terminated ASCII lines."""
    lines = [f"{seq} {gen_ns}" for seq, gen_ns in rows[-RING_LINES:]]
    return ("\n".join(lines) + "\n").encode("ascii") if lines else b""


def parse_ring(raw):
    """Parse a complete synthetic ring snapshot; reject partial/malformed data."""
    if not isinstance(raw, (bytes, bytearray)) or not raw:
        raise ValueError("empty")
    if not raw.endswith(b"\n"):
        raise ValueError("partial_line")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("encoding")
    rows = []
    for line in text.splitlines():
        parts = line.split(" ")
        if len(parts) != 2:
            raise ValueError("malformed")
        try:
            seq = int(parts[0], 10)
            gen_ns = int(parts[1], 10)
        except ValueError:
            raise ValueError("malformed")
        rows.append((seq, gen_ns))
    if not rows:
        raise ValueError("empty")
    return rows


class RingState:
    """Reader-side sequence/dedupe/feedback state, independent of real I/O."""

    def __init__(self, echo_clock=time.perf_counter_ns):
        self.clock = echo_clock
        self.next_expected = 0
        self.last_raw = None
        self.last_feedback_ns = None
        self.accepted = []
        self.batches = []
        self.gaps_ns = []
        self.timeout_gaps = []
        self.reject_count = 0
        self.duplicate_rows_ignored = 0
        self.duplicate_accepts = 0
        self.missing = 0
        self.first_new_content_ns = None
        self.first_complete_parse_ns = None
        self.first_accept_ns = None
        self.events = []

def _parse_and_apply(state, raw, poll_start_ns, read_end_ns, parse_ns, accept_clock=None):
    accept_clock = accept_clock or state.clock
    result = {"accepted": 0, "rejected": False, "changed": False}
    if raw is None:
        return result
    changed = raw != state.last_raw
    if changed:
        state.last_raw = raw
        if state.first_new_content_ns is None:
            state.first_new_content_ns = read_end_ns
        state.events.append({"kind": "new_content", "ns": read_end_ns})
    result["changed"] = changed
    if not raw:
        return result
    try:
        rows = parse_ring(raw)
    except ValueError:
        state.reject_count += 1
        result["rejected"] = True
        state.events.append({"kind": "reject", "ns": parse_ns,
                             "poll_start": poll_start_ns, "poll_end": parse_ns})
        return result
    prev_feedback = state.last_feedback_ns
    accepted_seq = []
    for seq, gen_ns in rows:
        if seq < state.next_expected:
            state.duplicate_rows_ignored += 1
            continue
        if seq > state.next_expected:
            state.missing += seq - state.next_expected
            state.events.append({"kind": "missing", "ns": parse_ns,
                                 "expected": state.next_expected, "seen": seq})
            state.next_expected = seq
        accept_ns = accept_clock()
        state.accepted.append({"seq": seq, "gen_ns": gen_ns, "accept_ns": accept_ns})
        accepted_seq.append(seq)
        if state.first_accept_ns is None:
            state.first_accept_ns = accept_ns
        state.next_expected = seq + 1
    if accepted_seq:
        # First accepted row timestamp equals its recorded accept_ns.
        first_accept = state.accepted[-len(accepted_seq)]["accept_ns"]
        last_accept = state.accepted[-1]["accept_ns"]
        if state.first_complete_parse_ns is None:
            state.first_complete_parse_ns = parse_ns
        batch = {"first_accept_ns": first_accept, "last_accept_ns": last_accept,
                 "count": len(accepted_seq), "first_seq": accepted_seq[0],
                 "last_seq": accepted_seq[-1], "parse_ns": parse_ns}
        state.batches.append(batch)
        if prev_feedback is not None:
            gap = first_accept - prev_feedback
            state.gaps_ns.append(gap)
            if gap > TIMEOUT_NS:
                state.timeout_gaps.append({"gap_ns": gap, "after_seq": accepted_seq[0] - 1,
                                           "next_seq": accepted_seq[0],
                                           "start_ns": prev_feedback, "end_ns": first_accept})
                state.events.append({"kind": "timeout_flag", "ns": first_accept,
                                     "gap_ns": gap, "seq": accepted_seq[0]})
        state.last_feedback_ns = last_accept
        state.events.append({"kind": "accept", "ns": first_accept,
                             "last_ns": last_accept, "count": len(accepted_seq),
                             "seq": accepted_seq[0]})
        state.events.append({"kind": "parse_ok", "ns": parse_ns,
                             "accepted": len(accepted_seq)})
        result["accepted"] = len(accepted_seq)
    else:
        state.events.append({"kind": "parse_ok", "ns": parse_ns, "accepted": 0})
    return result


def _sleep_until(target_ns):
    while True:
        now = time.perf_counter_ns()
        remaining = target_ns - now
        if remaining <= 0:
            return
        time.sleep(min(remaining / 1e9, 0.003))


def _interval_ns(cadence, index):
    if cadence == "control":
        return CONTROL_INTERVAL_NS
    return PROD_INTERVALS_NS[(index - 1) % 2]


def _percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(pct / 100 * len(ordered)) - 1))
    return ordered[index]


def _ms(ns):
    return None if ns is None else round(ns / 1_000_000, 3)


def _stats_ms(values):
    if not values:
        return {"median": None, "p95": None, "max": None}
    return {"median": _ms(median(values)), "p95": _ms(_percentile(values, 95)),
            "max": _ms(max(values))}


def _write_file(path, data, trace, partial=False):
    start = time.perf_counter_ns()
    with open(path, "wb") as stream:
        stream.write(data)
        stream.flush()
    end = time.perf_counter_ns()
    trace.append({"kind": "write", "start_ns": start, "return_ns": end,
                  "bytes": len(data), "partial": partial})
    return start, end


def run_scenario(name, cadence="prod_alt", publish_every=1, samples=37, fault=None,
                 window_ns=WINDOW_NS, inject_after=INJECT_AFTER):
    """Run one synthetic writer/reader scenario in a fresh temp directory."""
    window_ns = int(window_ns)
    inject_seq = inject_after + 1
    trace = []
    lock = threading.Lock()
    shared = {"accepted_count": 0, "last_feedback_ns": None}
    writer_done = threading.Event()
    reader_stop = threading.Event()
    state = RingState()
    actual_gen_intervals = []
    write_durations = []
    poll_count = 0
    poll_starts = []
    poll_ends = []

    with tempfile.TemporaryDirectory(prefix="pp_feedback_") as tmp:
        ring_path = tmp + "/ring.txt"
        open(ring_path, "wb").close()

        def writer():
            rows = []
            next_t = time.perf_counter_ns()
            hold_rows = []
            held = False
            try:
                for seq in range(samples):
                    if fault == "producer_pause" and seq == inject_seq:
                        # Wait until the reader has accepted inject_after, then pause window.
                        while True:
                            with lock:
                                if shared["accepted_count"] >= inject_after + 1:
                                    target = shared["last_feedback_ns"] + window_ns
                                    break
                            time.sleep(0.0005)
                        trace.append({"kind": "producer_pause_start", "ns": time.perf_counter_ns(),
                                      "seq": seq})
                        _sleep_until(target)
                        trace.append({"kind": "producer_pause_end", "ns": time.perf_counter_ns(),
                                      "seq": seq})
                        next_t = time.perf_counter_ns()
                    elif fault == "batch_merge" and seq == inject_seq:
                        hold_rows = []
                        held = True
                    _sleep_until(next_t)
                    gen_ns = time.perf_counter_ns()
                    if rows:
                        actual_gen_intervals.append(gen_ns - rows[-1][1])
                    rows.append((seq, gen_ns))
                    trace.append({"kind": "gen", "ns": gen_ns, "seq": seq})
                    if fault == "write_interrupted" and seq == inject_seq:
                        full = render_ring(rows)
                        partial = full[:-3] if len(full) > 3 else full[:-1]
                        if partial.endswith(b"\n"):
                            partial = partial[:-1]
                        start, end = _write_file(ring_path, partial, trace, partial=True)
                        trace.append({"kind": "partial_written", "ns": end, "seq": seq})
                        while True:
                            with lock:
                                if shared["accepted_count"] >= inject_after + 1:
                                    target = shared["last_feedback_ns"] + window_ns
                                    break
                            time.sleep(0.0005)
                        _sleep_until(target)
                        _write_file(ring_path, render_ring(rows), trace)
                        next_t = time.perf_counter_ns() + _interval_ns(cadence, seq + 1)
                        continue
                    if held:
                        hold_rows.append((seq, gen_ns))
                        if seq == inject_seq + 2:
                            with lock:
                                while shared["accepted_count"] < inject_after + 1:
                                    time.sleep(0.0005)
                                target = shared["last_feedback_ns"] + window_ns
                            _sleep_until(target)
                            _write_file(ring_path, render_ring(rows), trace)
                            held = False
                            next_t = time.perf_counter_ns() + _interval_ns(cadence, seq + 1)
                            continue
                    else:
                        publish = publish_every == 1 or seq % publish_every == 0
                        if publish:
                            start, end = _write_file(ring_path, render_ring(rows), trace)
                            write_durations.append(end - start)
                        next_t = gen_ns + _interval_ns(cadence, seq + 1)
            finally:
                # Flush held tail on normal end only.
                if held and hold_rows:
                    _write_file(ring_path, render_ring(rows), trace)
                writer_done.set()

        def reader():
            nonlocal poll_count
            last_pause = False
            next_poll = time.perf_counter_ns()
            while not reader_stop.is_set():
                if writer_done.is_set() and state.next_expected >= samples:
                    # One extra poll after writer completion is enough to settle.
                    break
                _sleep_until(next_poll)
                poll_start = time.perf_counter_ns()
                raw = None
                try:
                    with open(ring_path, "rb") as stream:
                        raw = stream.read()
                except OSError:
                    raw = None
                read_end = time.perf_counter_ns()
                parse_ns = time.perf_counter_ns()
                event_before = len(state.events)
                result = _parse_and_apply(state, raw, poll_start, read_end, parse_ns)
                trace.extend(state.events[event_before:])
                poll_end = time.perf_counter_ns()
                poll_count += 1
                poll_starts.append(poll_start)
                poll_ends.append(poll_end)
                trace.append({"kind": "poll", "start_ns": poll_start,
                              "end_ns": poll_end, "read_end_ns": read_end,
                              "parse_ns": parse_ns, "changed": result["changed"],
                              "rejected": result["rejected"],
                              "accepted": result["accepted"]})
                with lock:
                    shared["accepted_count"] = len(state.accepted)
                    shared["last_feedback_ns"] = state.last_feedback_ns
                if (fault == "reader_pause" and not last_pause
                        and state.next_expected == inject_seq):
                    last_pause = True
                    with lock:
                        target = (shared["last_feedback_ns"] or poll_end) + window_ns
                    trace.append({"kind": "reader_pause_start", "ns": time.perf_counter_ns()})
                    _sleep_until(target)
                    trace.append({"kind": "reader_pause_end", "ns": time.perf_counter_ns()})
                next_poll = time.perf_counter_ns() + POLL_NS
                if writer_done.is_set() and state.next_expected >= samples:
                    # Final read to catch any last write already done.
                    break
            reader_stop.set()

        w = threading.Thread(target=writer, name="feedback-writer", daemon=True)
        r = threading.Thread(target=reader, name="feedback-reader", daemon=True)
        w.start()
        r.start()
        w.join(timeout=max(5.0, samples * 0.002 + 5.0))
        reader_stop.set()
        r.join(timeout=2.0)

    # Final summary.
    generated = len([e for e in trace if e["kind"] == "gen"])
    accepted = len(state.accepted)
    missing = max(0, generated - accepted) + state.missing
    merged_batches = sum(1 for b in state.batches if b["count"] > 1)
    duplicate_accepts = 0
    seen = set()
    for item in state.accepted:
        if item["seq"] in seen:
            duplicate_accepts += 1
        seen.add(item["seq"])
    # Batch fail flags.
    expected_injections = []
    unexpected = []
    if fault in ("producer_pause", "write_interrupted", "reader_pause", "batch_merge"):
        expected_injections.append(fault + " ~360 ms no-new-feedback window")
        expected_timeouts = 1 if window_ns > TIMEOUT_NS else 0
        if len(state.timeout_gaps) < expected_timeouts:
            unexpected.append("missing expected timeout window")
        elif len(state.timeout_gaps) > expected_timeouts:
            unexpected.append("extra timeout windows")
        if fault != "write_interrupted" and state.reject_count:
            unexpected.append("unexpected partial parse rejection")
    elif publish_every == 6:
        if cadence == "control":
            expected_injections.append("six-row publication at control cadence (~100 ms gaps)")
        else:
            expected_injections.append("six-row publication cadence; timeout windows expected")
    else:
        if state.timeout_gaps:
            unexpected.append("timeout above 250 ms in nominal group")
        if state.reject_count:
            unexpected.append("unexpected rejection in nominal group")
    if missing:
        unexpected.append("missing sequences")
    if duplicate_accepts:
        unexpected.append("duplicate accepted sequences")
    if fault != "write_interrupted" and state.reject_count and fault not in ("producer_pause", "reader_pause", "batch_merge"):
        unexpected.append("unexpected rejection")
    if fault == "write_interrupted" and not state.reject_count:
        unexpected.append("partial write was not rejected")

    fault_window = None
    if fault in ("producer_pause", "write_interrupted", "reader_pause", "batch_merge") and state.timeout_gaps:
        gap = state.timeout_gaps[0]
        start_ns = gap["start_ns"]
        end_ns = gap["end_ns"]
        ordered = sorted(trace, key=lambda e: e.get("ns", e.get("start_ns", 0)))
        polls = [e for e in ordered if e["kind"] == "poll"
                 and start_ns <= e["start_ns"] <= end_ns + 20_000_000]
        changed_poll = next((e for e in polls if e["changed"]), None)
        parse_ok = next((e for e in ordered if e["kind"] == "parse_ok"
                         and e.get("accepted", 0) > 0
                         and start_ns <= e["ns"] <= end_ns + 20_000_000), None)
        gen_next = next((e for e in ordered if e["kind"] == "gen"
                         and e["seq"] == gap["next_seq"]), None)
        writes = [e for e in ordered if e["kind"] == "write" and e["start_ns"] >= start_ns
                  and e["start_ns"] <= end_ns + 20_000_000]
        write_start = writes[0] if writes else None
        write_partial = next((e for e in writes if e["partial"]), None)
        write_complete = next((e for e in writes if not e["partial"]), None)
        pause_start = next((e for e in ordered
                            if e["kind"] in ("producer_pause_start", "reader_pause_start")
                            and e["ns"] >= start_ns - 20_000_000), None)
        pause_end = next((e for e in ordered
                          if e["kind"] in ("producer_pause_end", "reader_pause_end")
                          and e["ns"] >= start_ns - 20_000_000), None)

        def off(ns):
            return _ms(ns - start_ns) if ns is not None else None

        fault_window = {
            "gap_ms": _ms(end_ns - start_ns),
            "gap_after_seq": gap["after_seq"],
            "gap_next_seq": gap["next_seq"],
            "gen_next_ms": off(gen_next["ns"] if gen_next else None),
            "write_start_ms": off(write_start["start_ns"] if write_start else None),
            "write_return_ms": off(write_start["return_ns"] if write_start else None),
            "partial_write_start_ms": off(write_partial["start_ns"] if write_partial else None),
            "partial_write_return_ms": off(write_partial["return_ns"] if write_partial else None),
            "complete_write_start_ms": off(write_complete["start_ns"] if write_complete else None),
            "complete_write_return_ms": off(write_complete["return_ns"] if write_complete else None),
            "poll_first_start_ms": off(changed_poll["start_ns"] if changed_poll else None),
            "poll_first_end_ms": off(changed_poll["end_ns"] if changed_poll else None),
            "first_new_content_ms": off(changed_poll["read_end_ns"] if changed_poll else None),
            "first_complete_parse_ms": off(parse_ok["ns"] if parse_ok else None),
            "next_accept_ms": off(end_ns),
            "pause_start_ms": off(pause_start["ns"] if pause_start else None),
            "pause_end_ms": off(pause_end["ns"] if pause_end else None),
            "merged_batch_next": next((b["count"] for b in state.batches
                                       if b["first_seq"] == gap["next_seq"]), None),
        }
    # First anomaly across all gaps > timeout, else None.
    first_anomaly = None
    if state.timeout_gaps:
        g = state.timeout_gaps[0]
        first_anomaly = {"gap_ms": _ms(g["gap_ns"]), "after_seq": g["after_seq"],
                         "next_seq": g["next_seq"], "reason": "no_new_feedback_gt_250ms"}
    return {
        "version": VERSION,
        "name": name,
        "cadence": cadence,
        "publish_every": publish_every,
        "fault": fault,
        "samples_generated": generated,
        "samples_accepted": accepted,
        "missing": max(0, generated - accepted),
        "duplicate_accepts": duplicate_accepts,
        "duplicate_rows_ignored": state.duplicate_rows_ignored,
        "reject_count": state.reject_count,
        "batches": len(state.batches),
        "merged_batches": merged_batches,
        "actual_generation_interval_ms": _stats_ms(actual_gen_intervals),
        "write_duration_ms": _stats_ms(write_durations),
        "feedback_gap_ms": _stats_ms(state.gaps_ns),
        "timeouts_over_250ms": len(state.timeout_gaps),
        "first_anomaly": first_anomaly,
        "expected_injections": expected_injections,
        "unexpected": sorted(set(unexpected)),
        "fault_window": fault_window,
        "poll_target_ms": POLL_NS / 1_000_000,
        "poll_count": poll_count,
        "last_feedback_seq": state.next_expected - 1,
    }


def run_all():
    out = []
    for name, cadence, publish_every, samples, fault in BASE_SCENARIOS:
        out.append(run_scenario(name, cadence, publish_every, samples, fault))
    return {"version": VERSION, "ring_lines": RING_LINES,
            "timeout_ms": TIMEOUT_NS / 1_000_000,
            "poll_target_ms": POLL_NS / 1_000_000,
            "scenarios": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=[s[0] for s in BASE_SCENARIOS])
    args = parser.parse_args()
    if args.scenario:
        name, cadence, publish_every, samples, fault = next(
            s for s in BASE_SCENARIOS if s[0] == args.scenario)
        print(json.dumps(run_scenario(name, cadence, publish_every, samples, fault),
                         ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(json.dumps(run_all(), ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
