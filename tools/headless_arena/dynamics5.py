"""Air projection, inclined coasting, and bounded step-up sweeps."""
import math
import numpy as np

Z=np.array([0.,0.,1.])


def validate(c):
    if 'level_wall' in c:
        p=c['level_wall']
        if (not isinstance(p,dict) or not all(type(p.get(k)) in (int,float) and math.isfinite(p[k]) and p[k]>0
                for k in ('rise_decay','rise_cutoff','sink')) or not 'wall_vertical_decay' in c):
            raise ValueError('invalid level wall response')
    if 'hop' in c:
        h=c['hop']
        if (not isinstance(h,dict) or 'series' not in c or not all(
                type(h.get(k)) in (int,float) and math.isfinite(h[k]) and 0<h[k]<1
                for k in ('window','scale','early_boost_window'))):
            raise ValueError('invalid hop response')
        if 'report_height' in h and not (type(h['report_height']) in (float,int) and 0<h['report_height']<=5):
            raise ValueError('invalid contact height')
    if 'series' not in c:return
    s=c['series']
    fields='projection air_accel slope_z slide_jump landing_tolerance step_height tangent_scale jump_along'.split()
    if not isinstance(s,dict) or not all(type(s.get(k)) in (int,float) and math.isfinite(s[k]) and s[k]>0 for k in fields):
        raise ValueError('invalid series parameters')
    band=s.get('jump_band')
    if not (isinstance(band,list) and len(band)==2 and all(type(x) in (float,int) for x in band) and 0<band[0]<band[1]<s['jump_along']):
        raise ValueError('invalid slide jump range')
    if not ('flat_slide' in c and 'air_response' in c and c['floor_z']<s['slope_z']<c['slide_floor_z']
            and s['step_height']<min(h['crouch'] for h in c['hulls'].values()) and 1<=s['tangent_scale']<1.1):
        raise ValueError('inconsistent series model')


def takeoff(c,low,gap):
    up=c['series']['slide_jump'] if low else c['jump']
    rule=c.get('hop')
    if rule and gap is not None and 0<=gap<rule['window']-1e-9:
        up*=rule['scale']
    return up


def timed_gap(c,age,flight,offset,height):
    # Only infer callback time on an uninterrupted same-height ballistic jump.
    if offset is None or flight is None or age is None:return age
    lead=c.get('hop',{}).get('report_height')
    if lead is None:return age
    elapsed,up,z=flight[:3]
    if abs(height-z)>c['skin']*4:return age
    disc=up*up-2*c['gravity']*(lead+height-z-sum(flight[3:]))
    if disc<=0:return age
    predicted=elapsed+offset-(up+math.sqrt(disc))/c['gravity']
    if abs(predicted-age)>2/c['hz']:return age
    return max(0.,predicted)


def steer(v,wish,dt,s):
    if not wish.any():return v
    push=min(max(0.,s['projection']-float(v@wish)),s['air_accel']*dt)
    return v+push*wish


def slope_slide(v,dt,c,n,axis):
    k=-math.log(c['slide_retention'])/n[2]
    bias=(c['slide_decel']/n[2]-c['gravity']*(n[:2]@axis))/k
    limit=c['flat_slide']['exit']
    t=dt
    if v<=limit:t=0.
    elif limit+bias>0:t=min(dt,math.log((v+bias)/(limit+bias))/k)
    final=(v+bias)*math.exp(-k*t)-bias
    return (v-final)/k-bias*t,max(0.,final),t<dt


def step_up(env,d,h):
    c=env.cfg
    lift=c['series']['step_height']
    origin=env.feet+Z*h[2]
    def sweep(o,v):return env.geo.trace(o,v,h-c['skin'],env.mode)
    if sweep(origin,Z*lift):return None
    horizontal=d.copy()
    horizontal[2]=0
    if sweep(origin+Z*lift,horizontal):return None
    above=origin+Z*lift+horizontal
    down=sweep(above,-Z*(lift+c['skin']*2))
    if not down or down[1][2]<c['floor_z']:return None
    gain=lift-down[0]*(lift+c['skin']*2)+c['skin']*2
    if not c['skin']*2<gain<=lift:return None
    return env.feet+horizontal+Z*gain
