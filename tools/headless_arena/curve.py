"""Spatial start signature for constant acceleration, independent of callback clocks."""
import math


def distance_at_speed(v,accel,rate):
    if not all(type(x) in (float,int) and math.isfinite(x) for x in (v,accel,rate)):
        raise ValueError('non-finite start value')
    if v<0 or accel<=0 or rate<=0:
        raise ValueError('invalid kinematic state')
    t=v/accel
    n=math.floor(t*rate)
    return accel*n*(n+1)/(2*rate*rate)+(t-n/rate)*v
