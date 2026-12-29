"""Measured straight-wall responses. All distances in HU. No world coordinates."""
import math
import numpy as np


def validate(cfg):
    if 'kick_coast' in cfg:
        r=cfg['kick_coast']
        if not (all(k in cfg for k in ('kick_up','flat_slide','series','hop')) and type(r)==list and len(r)==3
                and all(type(v) in (int,float) and math.isfinite(v) for v in r)
                and cfg['flat_slide']['cap']<r[0]<r[1] and 0<r[2]<r[0]):
            raise ValueError('kick landing range')
    if 'slide_lurch' in cfg:
        r=cfg['slide_lurch']
        if not ('air_response' in cfg and 'series' in cfg and type(r)==list and len(r)==4
                and all(type(x) in (float,int) and math.isfinite(x) for x in r)
                and 0<r[0]<r[1]<1 and cfg['sprint']<r[2]<r[3]):
            raise ValueError('slide lurch window')
    if 'air_hull_delay' in cfg:
        t=cfg['air_hull_delay']
        if not ('air_duck_time' in cfg and type(t) in (float,int) and 0<t<1):
            raise ValueError('landing hull')
    if 'kick_inward' in cfg:
        r=cfg['kick_inward']
        if not ('kick_out' in cfg and type(r)==dict and set(r)=={'degrees','normal','along'}
                and all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in r.values())
                and r['degrees']<90):
            raise ValueError('kick response')
        loss=1-math.cos(math.radians(r['degrees']))
        if loss*r['normal']>=cfg['kick_out'] or loss*r['along']>=cfg['kick_along']:
            raise ValueError('kick reversal')
    if 'wall_glide' in cfg:
        r=cfg['wall_glide']
        if not ('series' in cfg and type(r)==list and len(r)==4 and
                all(type(x) in (int,float) for x in r) and 0<r[0]<r[1]<r[2]<r[3]<90):
            raise ValueError('wall glide')
    if 'air_duck_time' in cfg:
        t=cfg['air_duck_time']
        if not ('hop' in cfg and type(t) in (int,float) and 0<t<1):
            raise ValueError('air duck time')
    if 'wall_down_curve' in cfg:
        rows=cfg['wall_down_curve']
        if not ('wall_pitch' in cfg and type(rows)==list and 2<=len(rows)<=16):raise ValueError('pitch table')
        prev=0.
        for r in rows:
            if not (type(r)==list and len(r)==4 and all(type(x) in (int,float) and math.isfinite(x) for x in r)
                    and prev<r[0]<=90 and r[1]>=0 and r[2]>0 and r[3]>0):raise ValueError('pitch row')
            prev=r[0]
    if 'coast_rejump' in cfg and (type(cfg['coast_rejump'])!=bool or 'hop' not in cfg):raise ValueError('coast jump')
    for name,fields in [('wall_pitch',{'up_limit','down_limit','intercept','slope'}),
                        ('wall_ledge',{'out','drop'})]:
        if name not in cfg: continue
        rec=cfg[name]
        if not (type(rec)==dict and set(rec)==fields and
                all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in rec.values())):
            raise ValueError(name)
    if 'wall_pitch' in cfg:
        r=cfg['wall_pitch']
        if not ('level_wall' in cfg and 0<r['up_limit']<=90 and r['down_limit']<=90 and
                r['intercept']>cfg['wall_speed'] and
                0<r['intercept']-r['up_limit']*r['slope']<cfg['wall_speed']):
            raise ValueError('pitch bounds')
    if 'wall_ledge' in cfg:
        r=cfg['wall_ledge']
        if not ('series' in cfg and 4*cfg['skin']<r['out']<=cfg['wall_reach'] and
                4*cfg['skin']<r['drop']<=cfg['series']['step_height']):
            raise ValueError('wall ledge')
    if 'wall_ground_release' in cfg:
        v=cfg['wall_ground_release']
        if type(v) not in (float,int) or not 0<v<cfg['jump']:raise ValueError('ground release')


def cap(cfg,pitch,horizontal,vertical):
    r=cfg.get('wall_pitch')
    if not r or pitch is None or pitch>=0:return horizontal,vertical
    # Cap the 3-D velocity only once acceleration reaches the observed envelope.
    limit=r['intercept']-r['slope']*min(r['up_limit'],-pitch)
    speed=math.hypot(horizontal,vertical)
    if speed<=limit:return horizontal,vertical
    return horizontal*limit/speed,vertical*limit/speed


def pitch_profile(cfg,angle):
    if not angle or angle<0 or 'wall_down_curve' not in cfg:return None
    rows=cfg['wall_down_curve']
    if angle>rows[-1][0]:return None
    base=cfg['level_wall']
    a=[0,base['rise_cutoff'],base['rise_decay'],base['sink']]
    for b in rows:
        if angle<=b[0]:
            f=(angle-a[0])/(b[0]-a[0])
            return dict(zip(('rise_cutoff','rise_decay','sink'),[u+(v-u)*f for u,v in zip(a[1:],b[1:])]))
        a=b


def follow_ledge(e,h,d,normal):
    """Only move outward on a clear sweep, with a lower support and a matching vertical riser."""
    cfg=e.cfg
    r=cfg.get('wall_ledge')
    if not r or normal is None or abs(normal[2])>1e-6 or d[2]>=0:return None
    skin=cfg['skin']
    shape=h-skin
    p=e.feet+np.array([0.,0.,h[2]])
    trace=e.geo.trace
    hit=trace(p,d,shape,e.mode)
    if not hit or hit[1][2]<cfg['slide_floor_z']:return None
    outward=r['out']*normal
    if trace(p,outward,shape,e.mode):return None
    down=np.array([0.,0.,-r['drop']+d[2]])
    base=trace(p+outward,down,shape,e.mode)
    if not base or base[1][2]<cfg['slide_floor_z']:return None
    drop=d[2]*hit[0]-down[2]*base[0]
    if not 4*skin<drop<=r['drop']:return None
    halfway=p+outward+np.array([0.,0.,hit[0]*d[2]-drop*.5])
    face=trace(halfway,-outward,shape,e.mode)
    if not face or face[1]@normal<.999:return None
    delta=outward*(1-face[0])+2*skin*normal
    if np.linalg.norm(delta)>r['out'] or trace(p,delta,shape,e.mode):return None
    if trace(p+delta,d,shape,e.mode):return None
    return delta


def slide_lurch(cfg,v,wish,age):
    window=cfg.get('slide_lurch')
    if not window:return None
    lo,hi,slow,fast=window
    speed=np.linalg.norm(v)
    if not (lo<=age<=hi and slow<=speed<=fast):return None
    a=cfg['air_response']
    if abs(wish@v)>a['alignment_margin']*speed:return None
    # Reuse the low-speed launch impulse as a velocity delta.
    _,along,across=a['turn_curve'][0]
    return v+(along-cfg['sprint'])*v/speed+across*wish
