"""Development sweeps over independent trials. Never sort a movement timeline."""
import math


def separation(rows):
    """Closest separated no/yes outcomes. Reject overlaps, missing groups or repeats with opposite results."""
    before,after=[],[]
    for t,event in rows:
        if type(t) not in (int,float) or not math.isfinite(t) or t<0 or type(event) is not bool:
            raise ValueError('invalid observation')
        (after if event else before).append(t)
    if not before or not after or max(before)>=min(after):
        raise ValueError('no separated boundary')
    return max(before),min(after)


def effective_decel(initial,final,distance,rate):
    """Post-step integration estimate. Final clipped bin and variable steps introduce rounding."""
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (initial,final,distance,rate)):
        raise ValueError('finite numbers required')
    if not (initial>final>=0 and distance>0 and rate>0):
        raise ValueError('invalid braking interval')
    return (initial-final)*(initial+final)/(2*distance+(initial-final)/rate)
