import math
_KEYS = ("trial", "kind", "t", "x", "y")

def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)): return False
    try: return math.isfinite(value)
    except (OverflowError, TypeError, ValueError): return False

def pair_edges(rows):
    if not isinstance(rows, list): raise ValueError("rows must be a list")
    pairs, down, last_trial = [], None, None
    for row in rows:
        if not isinstance(row, dict) or any(key not in row for key in _KEYS): raise ValueError("invalid row")
        trial, kind, t, x, y = (row[key] for key in _KEYS)
        if isinstance(trial, bool) or not isinstance(trial, int) or trial < 0: raise ValueError("invalid trial")
        if not isinstance(kind, str) or kind not in ("down", "up"): raise ValueError("invalid kind")
        if not all(_finite(v) for v in (t, x, y)): raise ValueError("invalid number")
        if last_trial is not None and trial < last_trial: raise ValueError("trial regression")
        if down is not None and trial != down[0]: raise ValueError("cross-trial pairing")
        if kind == "down":
            if down is not None: raise ValueError("duplicate down")
            down = (trial, t, x, y)
        else:
            if down is None: raise ValueError("missing down")
            elapsed = t - down[1]
            pairs.append({"trial": trial, "elapsed": elapsed, "distance": math.hypot(x - down[2], y - down[3]), "reversed": elapsed < 0})
            down = None
        last_trial = trial
    if down is not None: raise ValueError("missing up")
    return pairs
