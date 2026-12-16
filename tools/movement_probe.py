"""Phase 2 movement probe. No OS inputs, network access or game dependencies."""
from math import hypot
from tools.check_observations import iter_validated

# Absolute desired state, sampled against one game clock.
NEUTRAL = (0, 0, False)
PLAN = ((1.0, NEUTRAL), (1.5, (1, 0, False)), (3.0, NEUTRAL),
        (3.15, (0, 0, True)), (6.0, NEUTRAL))


def probe(lines, apply, release):
    """Feed live v1 JSONL. apply(seq, state) must acknowledge with literal True.

    The local adapter owns focus, session checks and a separate wall-clock
    watchdog. An observation measures the previous action, never the next.
    """
    first = last = start = None
    moved = stopped = airborne = landed = pressed = False
    count = 0
    try:
        for row in iter_validated(lines):
            now = row["time_s"]
            if first is None:
                first = now
            if last is not None and now - last > 0.125:
                raise ValueError("sampling_gap")
            last = now
            t = now - first
            count += 1
            x, y, _ = row["position"]
            vx, vy, vz = row["velocity"]
            ground = row["grounded"]
            axis = row["forward"]
            if t < 1:
                if ground is not True or hypot(vx, vy) > 1 or axis not in (0, None):
                    raise ValueError("unstable_start")
                start = x, y
            elif t < 2:
                if t > 1 and axis is not None and axis > 0 and hypot(x-start[0], y-start[1]) > 1:
                    moved = True
            elif t < 3:
                stopped = axis == 0 and ground is True and hypot(vx, vy) <= 1
            elif t < 6:
                if pressed and ground is False and vz > 0:
                    airborne = True
                if airborne and ground is True:
                    landed = True
            else:
                return dict(samples=count, forward=moved, stopped=stopped,
                            jump_sent=pressed, airborne=airborne, landed=landed)
            state = next(action for end, action in PLAN if t < end)
            if state[2] and (not stopped or pressed or ground is not True):
                state = NEUTRAL
            if apply(row["seq"], state) is not True:
                raise RuntimeError("action_unconfirmed")
            pressed |= state[2]
        raise ValueError("short_stream")
    finally:
        release()
