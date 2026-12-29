"""Flat-ground slide and isolated directional jumps. Units are HU and seconds."""
import math
import numpy as np


def validate(cfg):
    def positive(x):
        return type(x) in (float,int) and math.isfinite(x) and x>0
    if 'flat_slide' in cfg:
        s=cfg['flat_slide']
        if not (type(s) is dict and all(positive(s.get(k)) for k in
                ('entry','exit','boost','cap','forward_decel','recovery','entry_max'))
                and 'slide_decel' in cfg and positive(cfg.get('brake_decel')) and s['exit']<s['entry']<=s['entry_max']<s['cap']
                and s['entry']<=cfg['sprint']<=s['entry_max'] and s['exit']>cfg['crouch']):
            raise ValueError('flat_slide')
    if 'air_response' in cfg:
        a=cfg['air_response']
        if not (type(a) is dict and all(positive(a.get(k)) for k in
                ('diagonal_window','jump_drive','side_keep','side_drive','speed_margin','alignment_margin','minimum_cos','min_speed','max_speed'))
                and 'double_up' in cfg and max(a['side_keep'],a['alignment_margin'],a['minimum_cos'])<1
                and a['jump_drive']<a['min_speed']<a['max_speed'] and isinstance(a.get('turn_curve'),list)
                and isinstance(a.get('diagonal'),list) and len(a['diagonal'])==2 and all(map(positive,a['diagonal']))
                and len(a['turn_curve'])>=2
                and all(type(t) is list and len(t)==3 and all(map(positive,t)) for t in a['turn_curve'])
                and all(x[0]<y[0] for x,y in zip(a['turn_curve'],a['turn_curve'][1:]))):
            raise ValueError('air_response')


def air_velocity(v,wish,c,age,double):
    a=c.get('air_response')
    speed=np.linalg.norm(v)
    if a is None or age is None or speed==0 or not wish.any():
        return v,None
    aligned=(v@wish)/speed
    perpendicular=abs(aligned)<a['alignment_margin']
    sprint=abs(speed-c['sprint'])<=a['speed_margin']
    if double:
        # A newly pressed perpendicular axis and a double in the same step form a separate observation.
        if perpendicular and sprint:
            return v*a['side_keep']+wish*a['side_drive'],None
        if aligned>=a['minimum_cos'] and a['min_speed']<=speed<=a['max_speed']:
            return v+a['jump_drive']*(wish-v/speed),None
    elif sprint and age<=a['diagonal_window'] and abs(aligned-math.sqrt(.5))<a['alignment_margin']:
        side=wish-aligned*v/speed
        return v*(a['diagonal'][0]/speed)+side*(a['diagonal'][1]/np.linalg.norm(side)),'turn'
    elif perpendicular and sprint:
        knots=np.array(a['turn_curve'])
        # Only apply the early-turn curve within the observed jump interval.
        if age<=knots[-1,0]+.5/c['hz']:
            along=np.interp(age,knots[:,0],knots[:,1])
            across=np.interp(age,knots[:,0],knots[:,2])
            return v*(along/speed)+wish*across,'turn'
    return v,None


def slide_step(speed,forward,dt,c):
    s=c['flat_slide']
    k=-math.log(c['slide_retention'])
    bias=(s['forward_decel'] if forward else c['slide_decel'])/k
    to_exit=max(0,math.log((speed+bias)/(s['exit']+bias))/k)
    t=min(dt,to_exit)
    v=(speed+bias)*math.exp(-k*t)-bias
    distance=(speed-v)/k-bias*t
    if to_exit>dt:
        return distance,v,False
    left=dt-t
    if forward:
        return distance+c['crouch']*left,c['crouch'],True
    end=max(0,v-c['brake_decel']*left)
    return distance+(v*v-end*end)/(2*c['brake_decel']),end,True
