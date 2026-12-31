"""Opt-in paired offline measurements. No resimulation or change to the default gate."""
from dataclasses import replace
from itertools import combinations
from statistics import median
import math
import gate_extract11 as gx


def vertical_crossing(samples):
    """Estimate contact only for a bracketed flat vertical drop, without clamping."""
    i = next((i for i, s in enumerate(samples) if gx._is_floor_grounded(s)), None)
    if i is None or i < 2:
        return None
    if any(gx._is_wall_contact(s) for s in samples[:i+1]):
        return None
    prev, air, floor = samples[i-2:i+1]
    if not prev.t < air.t < floor.t:
        return None
    if any(not (math.dist(s.pos[:2], floor.pos[:2]) <= .01) for s in samples[:i]):
        return None
    gravity = (prev.vel[2]-air.vel[2])/(air.t-prev.t)
    h, speed = air.pos[2]-floor.pos[2], -air.vel[2]
    if not all(math.isfinite(v) and v>0 for v in (gravity,h,speed)):
        return None
    dt = 2*h/(math.sqrt(speed*speed+2*gravity*h)+speed)
    t = air.t+dt
    if not air.t < t <= floor.t:
        return None
    # Derived contact on a private trace. Preserve all raw samples in the caller.
    try:
        return gx.extract_freefall([*samples[:i],replace(floor,t=t),*samples[i+1:]])
    except ValueError:
        # Only the derived trace may fall back. paired() validates raw data first.
        return None


def flight_impulse(samples, original):
    """Use the median of airborne slope pairs, with no assumed gravity constant."""
    double = original.skill == 'double_jump'
    event, key = ('double','second_impulse') if double else ('kick','upward_speed')
    indices = [i for i,s in enumerate(samples) if event in s.events]
    if len(indices)!=1 or not indices[0]:
        return None
    i = indices[0]
    j = next((k for k in range(i+1,len(samples)) if gx._is_floor_grounded(samples[k])),None)
    if j is None or j-i < 4:
        return None
    air = samples[i:j]
    if any(s.grounded or gx._is_wall_contact(s) for s in air):
        return None
    if any(set(s.events) & {'jump','kick','double','impact','wall','land'} for s in air[1:]):
        return None
    slopes = [(a.vel[2]-b.vel[2])/(b.t-a.t) for a,b in combinations(air,2)]
    if not all(math.isfinite(x) and x>0 for x in slopes):
        return None
    first, prev = samples[i], samples[i-1]
    after = first.vel[2]+median(slopes)*(first.t-prev.t)
    value = after-prev.vel[2] if double else after
    if not math.isfinite(value) or value<=0 or after<=0:
        return None
    if double and original.direction['vz_after_sign']!=1:
        return None
    return replace(original,record={**original.record,key:float(value)})


def paired(skill, real, sim):
    """Require the legacy pair first. Use one method for both, independent of score."""
    extract = gx.EXTRACTORS[skill]
    a,b = extract(real),extract(sim)
    if skill=='freefall':
        x,y = vertical_crossing(real),vertical_crossing(sim)
        mode = 'bracketed'
    elif skill in ('double_jump','wall_kick'):
        x,y = flight_impulse(real,a),flight_impulse(sim,b)
        mode = 'median_slope'
    else:
        return a,b,'unchanged'
    if x is None or y is None:
        return a,b,'original_pair'
    return x,y,mode
