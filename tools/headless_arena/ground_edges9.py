"""Development diagnostics for flat +X sprint from rest. HU and seconds."""
import math
from motion import brake_distance


def flat_check(edges, remaining, cfg):
    """Estimate one substep from two forward-axis callbacks, not their script times."""
    if [q['kind'] for q in edges] != ['down','down','up']:
        raise ValueError('expected exactly two rising samples and one release')
    p,q,u = edges
    if not (p['trial']==q['trial']==u['trial'] and p['i']==q['i']<=u['i']
            and 0<=q['t']-p['t']<.025 and (p['f'],q['f'],u['f'])==(.5,1,0)):
        raise ValueError('ambiguous axis sequence')
    if not all(math.isfinite(z) for z in (remaining,p['x'],q['x'],p['vx'],q['vx'],u['vx'])):
        raise ValueError('nonfinite reading')
    if not (0<p['vx']<q['vx'] and 0<u['vx']<=cfg['sprint'] and remaining>=0 and q['x']>p['x']):
        raise ValueError('invalid motion')
    dt=(q['x']-p['x'])/q['vx']
    if not (.5<dt*cfg['start_hz']<1.5):
        raise ValueError('inconsistent substep')
    predicted=brake_distance(u['vx'],u['vx']/cfg['brake_decel'],cfg)
    return dict(step_s=dt,start_accel=(q['vx']-p['vx'])/dt,
                remaining_predicted=predicted,remaining_error=remaining-predicted)
