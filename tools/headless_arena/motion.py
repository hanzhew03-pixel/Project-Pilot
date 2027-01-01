"""Minimal kinematic pilot. HU, seconds, feet origin. No map constants."""
import math,json
from pathlib import Path
import numpy as np
from curve import distance_at_speed
import dynamics4,dynamics5,dynamics6
import substep11
import detach_clock13
import segments15
import tactical8
from series_math import world_axis

CONFIG = Path(__file__).with_name('physics_config.json')
Z = np.array([0.,0.,1.])


def velocity(v,wish,dt,cfg,wall=False):
    if wall:
        decay=cfg['wall_decay'] if wish else cfg.get('wall_idle_decay',cfg['wall_decay'])
        return wish+(v-wish)*math.exp(-decay*dt)
    if wish:
        return v+max(-cfg['accel']*dt,min(wish-v,cfg['accel']*dt))
    if cfg.get('brake_model','source')=='effective':
        return max(0.,v-cfg['brake_decel']*dt)
    return max(0.,v-max(v,cfg['stopspeed'])*cfg['sv_friction']*dt)


def brake_distance(v,t,cfg):
    """Cumulative distance under post-decrement integration, including a partial bin."""
    rate=cfg['brake_hz']
    dv=cfg['brake_decel']/rate
    u=t*rate
    n=min(math.floor(u),math.floor(v/dv))
    return (n*v-dv*n*(n+1)/2+max(0.,v-(n+1)*dv)*(u-n))/rate


def load(path=CONFIG):
    cfg=json.loads(Path(path).read_bytes())
    def valid(x):
        return type(x) in (float,int) and math.isfinite(x) and x>0
    for k in 'gravity walk sprint crouch jump wall_speed wall_decay wall_limit wall_reach wall_normal_z stopspeed accel hz skin floor_z'.split():
        if not valid(cfg[k]):
            raise ValueError(k)
    if not (type(cfg['sv_friction']) in (float,int) and 0<=cfg['sv_friction']<math.inf and
            cfg['wall_normal_z']<cfg['floor_z']<=1 and cfg['hull'] in cfg['hulls']):
        raise ValueError('config')
    if cfg.get('brake_model','source') not in ('source','effective'):
        raise ValueError('unknown braking law')
    if cfg.get('brake_model')=='effective' and not (valid(cfg.get('brake_decel')) and valid(cfg.get('brake_hz'))):
        raise ValueError('invalid braking strength')
    for group in [('start_accel','start_hz'),('wall_vertical_decay','wall_down_speed')]:
        if any(k in cfg for k in group) and not all(valid(cfg.get(k)) for k in group):
            raise ValueError('incomplete motion model')
    if cfg.get('wall_drive','project') not in ('project','tangent'):
        raise ValueError('invalid wall drive')
    if 'wall_idle_decay' in cfg and not valid(cfg['wall_idle_decay']):
        raise ValueError('invalid idle decay')
    if 'wall_camera' in cfg:
        profile=cfg['wall_camera']
        if (not isinstance(profile,dict) or not all(valid(profile.get(k)) for k in
                ('response_rate','outward_degrees','max_inward')) or
                max(profile['outward_degrees'],profile['max_inward'])>=90 or
                not math.isfinite(profile['response_rate']*cfg['wall_limit'])):
            raise ValueError('invalid wall camera')
    if 'kick_double_drive' in cfg and (type(cfg['kick_double_drive']) is not bool or
            not valid(cfg.get('air_response',{}).get('jump_drive'))):
        raise ValueError('invalid kick double drive')
    if 'sync_duck_kick' in cfg and (type(cfg['sync_duck_kick']) is not bool or
            (cfg['sync_duck_kick'] and not {'wall_camera','wall_detach'} <= cfg.keys())):
        raise ValueError('sync_duck_kick requires a boolean, wall_camera and wall_detach')
    if 'wall_detach' in cfg:
        d=cfg['wall_detach']
        if (not isinstance(d,dict) or not all(valid(d.get(k)) for k in
                ('window','outward','vertical_cap','drop_speed')) or
                not all(valid(cfg.get(k)) for k in ('kick_up','kick_along','kick_out','double_up'))
                or d['window']>=cfg['wall_limit'] or d['vertical_cap']<=cfg['kick_up']
                or type(d.get('ground_cancels_kick',False)) is not bool):
            raise ValueError('invalid wall detach')
    for k in ('walk_start_accel','wall_transfer_reach','wall_turn_rate','kick_up','kick_out','kick_along'):
        if k in cfg and not valid(cfg[k]):raise ValueError(k)
    if 'walk_start_accel' in cfg and 'start_hz' not in cfg:raise ValueError('start rate missing')
    if 'double_up' in cfg and not valid(cfg['double_up']):raise ValueError('double jump')
    if any(k in cfg for k in ('slide_decel','slide_retention','slide_window','slide_floor_z')):
        bounds=cfg.get('slide_window')
        if not (isinstance(bounds,list) and len(bounds)==2 and all(map(valid,bounds)) and bounds[0]<bounds[1]
                and valid(cfg.get('slide_floor_z')) and cfg['floor_z']<=cfg['slide_floor_z']<=1):
            raise ValueError('invalid slide bounds')
        if not valid(cfg.get('slide_decel')) or not valid(cfg.get('slide_retention')) or cfg['slide_retention']>=1:
            raise ValueError('invalid slide law')
    if ('wall_turn_rate' in cfg)!=('wall_transfer_reach' in cfg):raise ValueError('incomplete transfer')
    if len({'kick_out','kick_up','kick_along'}.intersection(cfg)) not in (0,3):
        raise ValueError('incomplete kick')
    for h in cfg['hulls'].values():
        if not valid(h.get('crouch_half',h['half'])) or h.get('crouch_half',h['half'])<=cfg['skin']:
            raise ValueError('invalid crouch width')
        if not (all(valid(h[k]) for k in ('half','stand','crouch')) and h['stand']>=h['crouch']
                and min(h['half'],h['crouch']/2)>cfg['skin']):
            raise ValueError('hull')
    dynamics4.validate(cfg)
    dynamics5.validate(cfg)
    dynamics6.validate(cfg)
    tactical8.validate(cfg)
    substep11.validate(cfg)
    if 'wall_contact_margin' in cfg and not (valid(cfg['wall_contact_margin']) and
            cfg['skin']<=cfg['wall_contact_margin']<cfg['wall_reach']):
        raise ValueError('wall approach margin')
    return cfg


class Arena:
    def __init__(self,geo,config=CONFIG,mode=None):
        self.geo=geo
        self.cfg=load(config)
        self.tactical=tactical8.Tactical()
        self.follow_layer=mode is None
        self.mode=self.cfg.get('clip_mode','off') if mode is None else mode
        if self.mode not in geo.layers:
            raise ValueError(self.mode)
        self.feet=None
        self.braking=None
        self.starting=None

    def set_layer(self,mode):
        if mode not in self.geo.layers:
            raise ValueError(mode)
        self.mode=mode
        self.follow_layer=False

    def passive_wall_yaw(self,entry_yaw):
        """Optional level, forward-only straight wall view with no mouse input.

        Call before step with the original entry yaw. Never apply to measured
        view samples. Return the original yaw outside the calibrated envelope.
        """
        if type(entry_yaw) not in (float,int) or not math.isfinite(entry_yaw):
            raise ValueError('entry yaw')
        p=self.cfg.get('wall_camera')
        n=self.wall_normal
        if (not p or n is None or self.turning or abs(n[2])>1e-6 or
                not 0<self.wall_age<self.cfg['wall_limit']):
            return entry_yaw
        tangent=np.array([-n[1],n[0]])
        along=float(tangent@self.vel[:2])
        if abs(along)<1e-6:return entry_yaw
        sign=1 if along>0 else -1
        heading=math.degrees(math.atan2(sign*tangent[1],sign*tangent[0]))
        inward=sign*((entry_yaw-heading+180)%360-180)
        if not 0<=inward<=p['max_inward']:return entry_yaw
        t=p['response_rate']*self.wall_age
        shift=(inward+p['outward_degrees'])*(1-(1+t)*math.exp(-t))
        return entry_yaw-sign*shift

    def half(self,crouch=False,cfg=None):
        cfg=self.cfg if cfg is None else cfg
        h=cfg['hulls'][cfg['hull']]
        width=h.get('crouch_half',h['half']) if crouch else h['half']
        return np.array([width,width,h['crouch' if crouch else 'stand']/2])

    def reload(self,path=CONFIG):
        new=load(path)
        mode=new.get('clip_mode','off') if self.follow_layer else self.mode
        if mode not in self.geo.layers:
            raise ValueError(mode)
        if self.feet is not None and self.geo.trace(self.feet+Z*self.half(self.hull_low,new)[2],Z*0,self.half(self.hull_low,new)-new['skin'],mode):
            raise ValueError('new hull obstructed; reset before switching')
        self.mode=mode
        self.after_kick=False
        self.detach_state=None
        self.cfg=new
        if "combat_tactical" not in new:self.tactical=tactical8.Tactical()
        self.air_duck_age=None
        self.flight_clock=None
        self.land_slide=False
        self.hop_age=None
        self.boost_credit=0.
        if 'flat_slide' not in new:
            self.in_slide=False
            self.recovery=0.
        if 'air_response' not in new:self.air_age=None
        if 'wall_turn_rate' not in new:self.turning=False
        self.braking=None
        self.starting=None
        self._air_sub=None
        self._wall_sub=None
        self._wall_driving=False
        self.wall_transition=None

    def overlap(self,feet,h):
        return self.geo.trace(feet+Z*h[2],Z*0,h-self.cfg['skin'],self.mode)

    def attach(self,feet,h,toward,reach=None):
        v=np.array(toward,float)
        v[2]=0
        if not np.linalg.norm(v):
            return None
        d=v/np.linalg.norm(v)*(self.cfg['wall_reach'] if reach is None else reach)
        hit=self.geo.trace(feet+Z*h[2],d,h-self.cfg['skin'],self.mode)
        if hit and abs(hit[1][2])<=self.cfg['wall_normal_z'] and hit[1]@d<0:
            return hit

    def reset(self,feet,crouch=False):
        p=np.array(feet,float)
        if self.overlap(p,self.half(crouch)):
            raise ValueError('spawn overlap')
        self.braking=None
        self.starting=None
        self.events=()
        self.wall_normal=None
        self.initial_frame=True
        self.tactical=tactical8.Tactical()
        self.hull_low=bool(crouch)
        self.hull_wait=None
        self.tucked_in_flight=False
        self.last_side=0
        self.air_duck_age=None
        self.landed_coast=False
        self.after_kick=False
        self.detach_state=None
        self.kicked_from=None
        self.turning=False
        self.double_available=False
        self.ground_transition=None
        self.wall_transition=None
        self.last_impact=None
        self.floor_touch=None
        self._air_sub=None
        self._wall_sub=None
        self._wall_driving=False
        self._sim_time=0.
        self._input_log=[]
        self._pre_input=((0.,0.),0.)
        self._last_view_yaw=None
        self.flight_clock=None
        self.land_slide=False
        self.hop_age=None
        self.boost_credit=0.
        self.held_jump=False
        self.air_age=None
        self.in_slide=False
        self.recovery=0.
        self.feet,self.vel,self.crouched,self.wall_age=p,np.zeros(3),crouch,0.
        return self.feet.copy()

    def step(self,direction=(0,0),sprint=False,crouch=False,jump=False,wall_side=None,*,sliding=False,view_yaw=None,view_pitch=None,jump_offset=None,confirmed_duck=None,tactical=False,view_yaw_start=None,wall_release_end=False):
        if self.feet is None:
            raise ValueError('reset first')
        c=self.cfg
        dt=1/c['hz']
        if type(wall_release_end) is not bool:
            raise ValueError('wall release edge must be boolean')
        if confirmed_duck is not None and (type(confirmed_duck)!=bool or not jump or not crouch or self.held_jump):
            raise ValueError('confirmation requires crouched jump edge')
        if jump_offset is not None and (not jump or type(jump_offset) not in (int,float)
                or not abs(jump_offset)<=dt/2+1e-9):
            raise ValueError('jump offset in seconds relative to nearest tick')
        if view_yaw_start is not None and (view_yaw is None or type(view_yaw_start) not in (int,float)
                or not math.isfinite(view_yaw_start)):
            raise ValueError('view_yaw_start requires finite view_yaw')
        wish=np.asarray(direction,float)
        if wish.shape!=(2,) or not np.isfinite(wish).all():
            raise ValueError('direction')
        raw_dir=(float(wish[0]),float(wish[1]))
        step_t0=self._sim_time
        self._sim_time+=dt
        vz_step_start=float(self.vel[2])
        feet_step_start=self.feet.copy()
        air_sub_cfg=c.get('air_substep')
        wall_sub_cfg=c.get('wall_substep')
        expiry_legs=None
        if air_sub_cfg is not None and view_yaw is not None:
            yaw_mode=air_sub_cfg.get('yaw_mode','hold')
            y_end=float(view_yaw)
            y_start=y_end if view_yaw_start is None and self._last_view_yaw is None else (
                float(view_yaw_start) if view_yaw_start is not None else self._last_view_yaw)
            if not self._input_log:
                self._pre_input=(raw_dir,y_start)
            if yaw_mode=='hold':
                self._input_log.append((step_t0,raw_dir,y_end))
            else:
                if self._input_log and abs(self._input_log[-1][0]-step_t0)<1e-12:
                    self._input_log[-1]=(step_t0,raw_dir,y_start)
                else:
                    self._input_log.append((step_t0,raw_dir,y_start))
                self._input_log.append((step_t0+dt,raw_dir,y_end))
            keep_after=step_t0-air_sub_cfg.get('input_delay',0.)-4*dt
            while len(self._input_log)>2 and self._input_log[1][0]<keep_after:
                self._input_log.pop(0)
        if view_yaw is not None:
            self._last_view_yaw=float(view_yaw)
        s5=c.get('series')
        if view_pitch is not None and (view_yaw is None or type(view_pitch) not in (int,float)
                                       or not -90<=view_pitch<=90):
            raise ValueError('pitch requires a local view')
        pitched=(view_pitch is not None and 'wall_pitch' in c and
                 -90<=view_pitch<=c['wall_pitch']['down_limit'])
        level=c.get('level_wall') if (view_pitch==0 or pitched) and wish[0]>0 and not wish[1] else None
        if wall_side is not None and wish[0]>0 and not wish[1]:
            level=dynamics6.pitch_profile(c,view_pitch) or level
        side=int(np.sign(wish[1])) if view_yaw is not None and wish[0]==0 else 0
        if view_yaw is not None:
            wish=np.asarray(world_axis(view_yaw,*wish))
        if sliding:
            if not crouch or jump or wall_side is not None or np.linalg.norm(wish)>0 or 'slide_decel' not in c:
                raise ValueError('passive slide needs neutral axes and crouch')
        if not crouch and self.hull_low and self.overlap(self.feet,self.half()):
            crouch=True
        h=self.half(crouch)
        skin=c['skin']
        floor=self.geo.trace(self.feet+Z*h[2],-Z*skin*4,h-skin,self.mode)
        if (self.initial_frame and wall_side is not None and view_pitch is not None and
                floor and floor[1][2]>=c['floor_z'] and not jump and
                0<self.vel[2]<=c.get('wall_ground_release',0)):
            self.vel[2]=0.
        self.initial_frame=False
        grounded=bool(floor and floor[1][2]>=c['floor_z'] and self.vel[2]<=0)
        # Airborne duck request, actual collision shape and retention flag have
        # different transition times. Ground contact terminates the pending shape.
        gate=c.get('air_hull_delay')
        wait=self.hull_wait
        tuck=False
        if not gate or not crouch or grounded or wall_side is not None or jump:
            wait=None
        elif wait is not None:
            tuck=wait+dt>=gate-1e-9
            wait=None if tuck else wait+dt
        elif not self.crouched and self.air_age is not None:
            wait=0.
        if wait is not None:
            h=self.half(False)
        if sliding and (not grounded or floor[1][2]<c['slide_floor_z'] or not c['slide_window'][0]<=np.linalg.norm(self.vel[:2])<=c['slide_window'][1]):
            raise ValueError('slide outside measured flat coast')
        ability=c.get('combat_tactical')
        if type(tactical)!=bool or (tactical and not ability):raise ValueError('tactical unavailable')
        boosted=ability and self.tactical.step(ability,tactical,dt)
        pending_transition=None
        prior_impact=self.last_impact
        if self.flight_clock is not None:self.flight_clock[0]+=dt
        self.ground_transition=None
        self.wall_transition=None
        self.last_impact=None
        self.floor_touch=None
        was_low=self.crouched
        self.hull_wait=wait
        self.hull_low=bool(crouch and wait is None)
        if grounded:self.tucked_in_flight=False
        if tuck and not self.tucked_in_flight:
            self.tucked_in_flight=True
            # Airborne shape change preserves the centre. No displacement on landing.
            lift=self.half()[2]-h[2]
            self.feet[2]+=lift
            if self.flight_clock is not None:self.flight_clock.append(float(lift))
        side_edge=bool(side and not self.last_side)
        self.last_side=side
        self.crouched=crouch
        pressed=jump and not self.held_jump
        self.held_jump=bool(jump)
        jump=pressed
        if grounded:self.double_available=False
        wall=self.attach(self.feet,h,wall_side) if wall_side is not None and not grounded else None
        self.events=()
        previous=self.wall_normal
        # The reach query can see a low step before the pilot reaches the runnable wall.
        # Preserve the reach for existing contacts and for tangential attachment.
        if (wall and previous is None and 'wall_contact_margin' in c
                and view_pitch is not None and self.vel@wall[1]<-1e-6
                and wall[0]*c['wall_reach']>c['wall_contact_margin']):
            wall=None
        turn_velocity=None
        if self.kicked_from is not None:
            if grounded or not self.attach(self.feet,h,-self.kicked_from):
                self.kicked_from=None
            elif wall and wall[1]@self.kicked_from>.98:
                wall=None
        if previous is not None and wall is None and not grounded and wall_side is not None and 'wall_transfer_reach' in c:
            # Only extend an existing contact. A new wall still needs normal entry.
            for v in (-previous,[-previous[0],0,0],[0,-previous[1],0]):
                hit=self.attach(self.feet,h,v,c['wall_transfer_reach'])
                if hit and hit[1]@previous>0:
                    wall=hit
                    break
        # A full number of 60 Hz steps can accumulate just below the limit.
        wall_expired = self.wall_age >= c['wall_limit'] - 1e-12
        natural=(wall_expired and previous is not None and wall is not None
                 and not grounded and not self.turning and abs(previous[2])<1e-6
                 and wall[1]@previous>.99999)
        if (wall_expired and previous is not None and wall is not None
                and (wall_sub_cfg is not None or (natural and 'wall_detach' in c))
                and pressed and (jump_offset or 0)<0):
            # An edge just before expiry still belongs to the attached step.
            natural=wall_expired=False
        if not wall or wall_expired:
            if previous is not None:
                self.wall_transition=dict(
                    kind='limit' if wall_expired else 'detach',
                    time=0.,normal=previous.copy(),pre_feet=feet_step_start.copy(),
                    pre_vel=self.vel.copy(),contact_feet=self.feet.copy(),
                    contact_vel=self.vel.copy(),wall_age=float(self.wall_age))
            if wall_expired and wall_sub_cfg is not None and previous is not None:
                self.kicked_from=previous.copy()
                self.double_available=True
            self.wall_normal=None
            self.turning=False
            self._wall_sub=None
            self._wall_driving=False
        mag=np.linalg.norm(wish)
        if mag:
            wish=wish/mag
        self.recovery=max(0.,self.recovery-dt)
        flat=c.get('flat_slide')
        hop=c.get('hop')
        if not hop or not grounded:
            self.hop_age=None
        elif self.air_age is not None:
            self.hop_age=0.
        elif self.hop_age is not None:
            self.hop_age+=dt
        # Airborne forced duck starts before the boosted slide. Ground-only slides
        # still use the original early window relative to their own entry.
        if not crouch or wall or 'air_duck_time' not in c:
            self.air_duck_age=None
        elif not was_low and not grounded and (self.vel[2]<0 or gate) and self.air_age is not None:
            self.air_duck_age=0.
        elif self.air_duck_age is not None:
            self.air_duck_age+=dt
        expired=False
        if hop and self.in_slide:
            expired=(self.air_duck_age+(jump_offset or 0.)>=c['air_duck_time']-1e-9 if self.air_duck_age is not None
                     else self.recovery<=flat['recovery']-hop['early_boost_window'])
        # Optional engine confirmation is for paired diagnostics only. Keep the
        # initial boost amount until the edge so a late observation can be used.
        if self.air_duck_age is not None:
            expired=jump and (expired if confirmed_duck is None else confirmed_duck)
        if not hop or not self.in_slide or expired:
            self.boost_credit=0.
        speed=np.linalg.norm(self.vel[:2])
        forward=bool(mag and wish@self.vel[:2]>=speed*(1-1e-6))
        grade=bool(s5 and grounded and s5['slope_z']<=floor[1][2]<c['slide_floor_z'])
        from_slide=bool(s5 and self.in_slide and grounded and crouch and jump)
        carry_speed=from_slide and self.landed_coast and c.get('coast_rejump',False)
        landing=bool(s5 and grounded and self.land_slide and crouch)
        self.land_slide=bool(s5 and crouch and (from_slide or (not grounded and not wall and self.vel[2]<0)))
        eligible=bool(flat and grounded and not sliding and crouch and not jump
                      and (grade or floor[1][2]>=c['slide_floor_z']) and (forward or not mag))
        if not eligible or speed<1e-8:
            if self.in_slide and grounded and not crouch and not jump:
                self.events=('slide_cancel',)
            self.in_slide=False
            self.landed_coast=False
        from_run=flat and not was_low and forward and flat['entry']<=speed<=flat['entry_max']
        from_air=landing and flat and flat['entry']<=speed<=max(flat['entry_max']+s5['landing_tolerance'],flat['cap'] if self.recovery>0 else 0)
        high=c.get('kick_coast')
        if wall or (grounded and not crouch):self.after_kick=False
        fast=bool(high and self.after_kick and grounded and not mag and crouch and not grade
                  and high[0]<=speed<=high[1] and (landing or self.landed_coast or from_slide))
        stim_motion=bool(boosted and 'wall_ratio' in ability)
        stim_slide=bool(stim_motion and grounded and floor[1][2]>=c['slide_floor_z']
                        and ability['slide_low']<=speed<=c['sprint']*ability['sprint_ratio']+.01
                        and ((not was_low and forward) or landing or self.in_slide))
        if eligible and stim_slide:
            self.in_slide=True
            self.landed_coast=True
            self.boost_credit=0.
            self.events=('slide',)
        elif eligible and fast:
            self.in_slide=True
            self.landed_coast=True
            self.boost_credit=0.
            self.events=('slide',)
        elif eligible and (from_run or from_air):
            self.landed_coast=bool(from_air and self.recovery>1e-8)
            self.in_slide=True
            self.events=('slide',)
            if self.recovery<=1e-8:
                if hop:self.boost_credit=min(flat['boost'],flat['cap']-speed)
                self.vel[:2]*=min(speed+flat['boost'],flat['cap'])/speed
                self.events+=('slide_boost',)
            self.recovery=flat['recovery']
        if grounded or wall:
            self.air_age=None
            self._air_sub=None
        coast=grounded and not self.in_slide and not sliding and not jump and not mag and c.get('brake_model')=='effective'
        if not coast:
            self.braking=None
        terminal=None
        terminal_z=None
        wall_tangent=None
        gravity=c['gravity']
        launch=c.get('start_accel' if sprint else 'walk_start_accel')
        drive=grounded and mag and not jump and not crouch and launch is not None
        if not drive:
            self.starting=None
        detach=c.get('wall_detach')
        detach_allowed=(detach and not stim_motion and not crouch and view_pitch==0 and
                  direction[0]>0 and not direction[1])
        if grounded or wall or not detach_allowed:self.detach_state=None
        if natural and detach_allowed:
            self.kicked_from=previous.copy()
            self.detach_state=(0.,previous.copy())
            self.double_available=True
            self.vel[:2]+=previous[:2]*(detach['outward']-self.vel[:2]@previous[:2])
            self.vel[2]=-detach['drop_speed']
            self.wall_age=0.
            self.events=('wall_detach',)
            wall=None
            if self.wall_transition is not None:
                self.wall_transition['post_dt']=dt
                self.wall_transition['post_velocity']=self.vel.copy()
        if wall and not wall_expired:
            self.flight_clock=None
            tangent=np.cross(Z,wall[1])
            tangent/=np.linalg.norm(tangent)
            along=tangent[:2]@wish
            # Keep input sign, discard the component pressing into the wall.
            if c.get('wall_drive')=='tangent' and abs(along)>1e-6 and wish@wall[1][:2]<=0:
                along=math.copysign(1.,along)
            wall_boost=stim_motion and not self.turning and abs(wall[1][2])<1e-6 and view_pitch in (None,0) and view_yaw is not None and direction[0]>0 and not direction[1]
            target=c['wall_speed']*along*(ability['wall_ratio'] if wall_boost else 1.)
            incoming=self.vel[:2].copy()
            component=self.vel@tangent
            if previous is None:
                self.events=('wall',)
                self._wall_sub=None
                self.wall_transition=dict(
                    kind='entry',time=0.,normal=wall[1].copy(),
                    pre_feet=feet_step_start.copy(),pre_vel=self.vel.copy(),
                    contact_feet=self.feet.copy(),
                    contact_vel=(self.vel-min(0.,float(self.vel@wall[1]))*wall[1]).copy(),
                    wall_age=0.)
            elif 0<wall[1]@previous<.95 and 'wall_transfer_reach' in c and component*target>0:
                self.events=('wall_transfer',)
                self.turning=True
                self._wall_sub=None
            if self.turning and component*target<=0:
                self.turning=False
            if self.turning:
                component=math.copysign(np.linalg.norm(self.vel[:2]),component)
            self.wall_normal=wall[1].copy()
            split_kick=(jump and wall_sub_cfg is not None and detach_allowed
                        and not self.turning and abs(wall[1][2])<1e-6
                        and jump_offset is not None and jump_offset>0
                        and self.wall_age+jump_offset>=c['wall_limit']-1e-12)
            if jump and 'kick_up' in c and not split_kick:
                pre_kick_age=float(self.wall_age)
                self.vel[:2]=tangent[:2]*velocity(component,target,dt,c,True)
                normal=wall[1][:2]/np.linalg.norm(wall[1][:2])
                impulse=math.copysign(c['kick_along'],along) if abs(along)>1e-6 else 0.
                if self.turning and np.linalg.norm(incoming)>1:
                    axis=incoming/np.linalg.norm(incoming)
                    out=np.array([-axis[1],axis[0]])
                    if out@normal<0:out=-out
                    self.vel[:2]=incoming+abs(impulse)*axis+out*c['kick_out']
                else:
                    outward=c['kick_out']
                    # A new duck edge on a sustained, straight wall kick.
                    # No separate detachment event or additional vertical impulse.
                    if (c.get('sync_duck_kick') and crouch and not was_low
                            and previous is not None and previous@wall[1]>.9999
                            and not self.turning and abs(wall[1][2])<1e-6
                            and direction[0]>0 and not direction[1] and view_pitch==0
                            and component*impulse>0 and pre_kick_age>dt
                            and abs(wish@normal)<=math.sin(math.radians(c['wall_camera']['outward_degrees']))+1e-9
                            and jump_offset in (None,0)):
                        outward+=detach['outward']
                    response=c.get('kick_inward')
                    if (response and view_pitch==0 and direction[0]>0 and not direction[1] and
                            component*impulse>0 and wish@normal<0 and abs(wall[1][2])<1e-6):
                        # Looking into the wall reduces both horizontal components.
                        loss=1-max(math.cos(math.radians(response['degrees'])),abs(wish@tangent[:2]))
                        outward-=response['normal']*loss
                        impulse-=math.copysign(response['along']*loss,impulse)
                    self.vel[:2]=(component+impulse)*tangent[:2]+normal*outward
                self.turning=False
                turn_velocity=None
                self.vel[2]=c['kick_up']
                self.after_kick=True
                self.kicked_from=self.wall_normal
                self.wall_normal=None
                self.wall_age=0.
                self._wall_sub=None
                self._wall_driving=False
                self.wall_transition=dict(
                    kind='kick',time=0.,normal=wall[1].copy(),
                    pre_feet=feet_step_start.copy(),
                    pre_vel=np.array([incoming[0],incoming[1],vz_step_start]),
                    contact_feet=self.feet.copy(),contact_vel=self.vel.copy(),
                    wall_age=pre_kick_age)
                self.events+=('kick',)
                self.double_available=True
                gravity=c['gravity']
            elif wall_sub_cfg is not None:
                if previous is not None and self._wall_driving and abs(target)<=1e-6:
                    dt_idle=min(1.0/float(wall_sub_cfg['rate']),max(0.0,float(c['wall_limit'])-float(self.wall_age)))
                    if dt_idle>1e-12:
                        td1,zd1,vt1,vz1,_,_,_=substep11.wall_step_substep(
                            component,vz_step_start,0.0,dt_idle,c,wall_age=self.wall_age,
                            level=level,pitched=pitched,view_pitch=view_pitch,
                            turning=self.turning,vertical_wall=abs(wall[1][2])<1e-6,
                            state=None)
                        post_idle_feet=feet_step_start+np.array([tangent[0]*td1,tangent[1]*td1,zd1])
                        post_idle_vel=np.array([tangent[0]*vt1,tangent[1]*vt1,vz1])
                    else:
                        post_idle_feet=feet_step_start.copy()
                        post_idle_vel=self.vel.copy()
                    self.wall_transition=dict(
                        kind='release',time=0.,normal=wall[1].copy(),
                        pre_feet=feet_step_start.copy(),pre_vel=self.vel.copy(),
                        contact_feet=self.feet.copy(),contact_vel=self.vel.copy(),
                        post_idle_time=float(dt_idle),
                        post_idle_feet=post_idle_feet,
                        post_idle_vel=post_idle_vel,
                        wall_age=float(self.wall_age))
                edge=bool(wall_release_end and previous is not None and self._wall_driving
                      and not self.turning and not jump and not crouch and not stim_motion
                      and abs(target)>1e-6 and direction[0]>0 and not direction[1] and view_pitch==0
                      and abs(wall[1][2])<1e-6 and previous@wall[1]>.9999
                      and self.wall_age+dt<c['wall_limit']-1e-12)
                self._wall_driving=abs(target)>1e-6 and not edge
                if edge:
                    self.events+=('wall_release',)
                tan_disp,z_disp,vt_end,vz_end,used_dt,hit_limit,next_wstate=substep11.wall_step_substep(
                    component,vz_step_start,target,dt,c,wall_age=self.wall_age,
                    level=level,pitched=pitched,view_pitch=view_pitch,
                    turning=self.turning,vertical_wall=abs(wall[1][2])<1e-6,
                    state=self._wall_sub,release_at_end=edge)
                post_dt=dt-used_dt
                push=None
                if hit_limit and post_dt>1e-12:
                    at_limit=self.feet+np.array([tangent[0]*tan_disp,tangent[1]*tan_disp,z_disp])
                    vel_at_limit=np.array([tangent[0]*vt_end,tangent[1]*vt_end,vz_end])
                    self.wall_transition=dict(
                        kind='limit',time=float(used_dt),normal=wall[1].copy(),
                        pre_feet=feet_step_start.copy(),pre_vel=vel_at_limit.copy(),
                        contact_feet=at_limit.copy(),contact_vel=vel_at_limit.copy(),
                        post_dt=float(post_dt),
                        wall_age=float(c['wall_limit']))
                    if detach_allowed and not self.turning and abs(wall[1][2])<1e-6:
                        expiry_legs=[(at_limit-self.feet,vel_at_limit)]
                        self.detach_state=(post_dt,wall[1].copy())
                        self.events+=('wall_detach',)
                        push=wall[1][:2]*detach['outward']
                        push_disp=push*post_dt
                        vz_end=-detach['drop_speed']
                        self.wall_transition['post_velocity']=np.array([*(tangent[:2]*vt_end+push),vz_end])
                    # Resolve timeout first on a tie. The normal kick acts only
                    # during the portion of the frame after the jump edge.
                    tail=post_dt
                    if split_kick:
                        gap=max(0.,jump_offset-used_dt)
                        tail=post_dt-gap
                        if gap>1e-12:
                            before=self.wall_transition['post_velocity']
                            expiry_legs.append((before*gap-.5*Z*c['gravity']*gap**2,
                                                before-Z*c['gravity']*gap))
                        tan_disp+=vt_end*gap
                        z_disp+=vz_end*gap-.5*c['gravity']*gap**2
                        vz_end=min(c['kick_up'],vz_end-c['gravity']*gap+detach['vertical_cap'])
                        vt_end+=math.copysign(c['kick_along'],vt_end)
                        extra=wall[1][:2]*c['kick_out']
                        push_disp+=extra*tail
                        push+=extra
                        self.wall_transition['kick_time']=float(jump_offset)
                        self.detach_state=None
                        self.events+=('kick',)
                        self.after_kick=True
                        self.air_age=None
                    tan_disp+=vt_end*tail
                    z_disp+=vz_end*tail-.5*c['gravity']*tail*tail
                    vz_end-=c['gravity']*tail
                    self.kicked_from=wall[1].copy()
                    self.double_available=True
                    self.wall_normal=None
                    self.wall_age=0.
                    self._wall_sub=None
                    self._wall_driving=False
                else:
                    self.wall_age+=used_dt
                    self._wall_sub=next_wstate
                wall_tangent=tangent[:2].copy()
                self.vel[:2]=tangent[:2]*(tan_disp/dt)
                self.vel[2]=z_disp/dt
                terminal=tangent[:2]*vt_end
                if push is not None:
                    self.vel[:2]+=push_disp/dt
                    terminal+=push
                    expiry_legs.append((np.array([*terminal,vz_end+.5*c['gravity']*tail])*tail,
                                        np.array([*terminal,vz_end])))
                terminal_z=vz_end
                gravity=0.
                if self.turning:
                    theta=math.atan2(incoming[1],incoming[0])
                    angle=math.atan2(terminal[1],terminal[0])
                    diff=math.remainder(angle-theta,2*math.pi)
                    step=math.radians(c['wall_turn_rate'])*dt
                    if abs(diff)<=step:
                        self.turning=False
                    else:
                        theta+=math.copysign(step,diff)
                        turn_velocity=np.linalg.norm(terminal)*np.array([math.cos(theta),math.sin(theta)])
                        terminal=None
            else:
                if previous is not None and self._wall_driving and abs(target)<=1e-6:
                    self.wall_transition=dict(
                        kind='release',time=0.,normal=wall[1].copy(),
                        pre_feet=feet_step_start.copy(),pre_vel=self.vel.copy(),
                        contact_feet=self.feet.copy(),contact_vel=self.vel.copy(),
                        wall_age=float(self.wall_age))
                self._wall_driving=abs(target)>1e-6
                self.vel[:2]=tangent[:2]*velocity(component,target,dt,c,True)
                if self.turning:
                    # Contact constrains displacement before the velocity heading catches up.
                    theta=math.atan2(incoming[1],incoming[0])
                    angle=math.atan2(self.vel[1],self.vel[0])
                    diff=math.remainder(angle-theta,2*math.pi)
                    step=math.radians(c['wall_turn_rate'])*dt
                    if abs(diff)<=step:
                        self.turning=False
                    else:
                        theta+=math.copysign(step,diff)
                        turn_velocity=np.linalg.norm(self.vel[:2])*np.array([math.cos(theta),math.sin(theta)])
                if abs(target)>1e-6 and 'wall_vertical_decay' in c:
                    # Split the exponential change into two half impulses around the sweep.
                    vz=self.vel[2]
                    rate,sink=c['wall_vertical_decay'],c['wall_down_speed']
                    if level and not self.turning and abs(wall[1][2])<1e-6:
                        sink=level['sink']
                        if vz>level['rise_cutoff']:rate=level['rise_decay']
                    end=(vz+sink)*math.exp(-rate*dt)-sink
                    if pitched and level and not self.turning and abs(wall[1][2])<1e-6 and not jump:
                        horizontal,end=dynamics6.cap(c,view_pitch,self.vel@tangent,end)
                        self.vel[:2]=horizontal*tangent[:2]
                    gravity=(vz-end)/dt
                self.wall_age+=dt
        elif grounded:
            target=c['crouch' if crouch else 'sprint' if sprint else 'walk']
            stim_sprint=bool(boosted and sprint and not crouch and not jump and not grade)
            if stim_sprint:target*=ability['sprint_ratio']
            speed=np.linalg.norm(self.vel[:2])
            if drive and speed<1e-8:
                self.starting=(wish.copy(),0.,target)
            if self.starting is not None and (np.linalg.norm(wish-self.starting[0])>1e-7 or self.starting[2]!=target):
                self.starting=None
            if fast and jump:
                self.vel[:2]*=(speed-high[2])/speed
                self.boost_credit=0.
            elif from_slide:
                lo,hi=s5['jump_band']
                if self.boost_credit and speed>s5['jump_along']:
                    self.vel[:2]*=max(0.,speed-self.boost_credit)/speed
                elif not carry_speed and forward and lo<=speed<=(s5['jump_along'] if self.boost_credit else hi):
                    self.vel[:2]*=s5['jump_along']/speed
                self.boost_credit=0.
            elif self.in_slide:
                axis=self.vel[:2]/speed
                if stim_slide:
                    rate=ability['slide_decay']
                    end=speed*math.exp(-rate*dt)
                    dx=(speed-end)/rate
                    exit_slide=False
                elif grade:
                    dx,end,exit_slide=dynamics5.slope_slide(speed,dt,c,floor[1],axis)
                else:
                    dx,end,exit_slide=dynamics4.slide_step(speed,forward,dt,c)
                terminal=axis*end
                self.vel[:2]=axis*(dx/dt)
                if exit_slide:
                    self.events+=('slide_exit',)
                    self.in_slide=False
            elif sliding:
                # Caller marks an already-established slide. No speculative entry boost.
                rate=-math.log(c['slide_retention'])
                offset=c['slide_decel']/rate
                end=(speed+offset)*math.exp(-rate*dt)-offset
                distance=(speed-end)/rate-offset*dt
                terminal=self.vel[:2]*max(0.,end)/speed
                self.vel[:2]*=max(0.,distance)/(dt*speed)
                self.events=('slide',)
            elif self.starting is not None:
                axis,t,_=self.starting
                accel,rate=launch,c['start_hz']
                def advance(seconds):
                    return distance_at_speed(min(target,accel*seconds),accel,rate)+max(0.,seconds-target/accel)*target
                self.vel[:2]=axis*((advance(t+dt)-advance(t))/dt)
                terminal=axis*min(target,accel*(t+dt))
                if t<target/accel<=t+dt:
                    pending_transition=('target',target/accel-t)
                self.starting=(axis,t+dt,target) if accel*(t+dt)<target else None
            elif mag:
                diff=wish*target-self.vel[:2]
                accel=c.get('start_accel',c['accel']) if stim_sprint and forward else c['accel']
                self.vel[:2]+=diff*min(1,accel*dt/max(np.linalg.norm(diff),1e-12))
            elif speed and coast:
                if self.braking is None:
                    self.braking=(speed,0.)
                v,t=self.braking
                dx=brake_distance(v,t+dt,c)-brake_distance(v,t,c)
                terminal=self.vel[:2]*max(0.,v-c['brake_decel']*(t+dt))/speed
                self.vel[:2]*=max(0.,dx)/(dt*speed)
                self.braking=(v,t+dt)
                if t<v/c['brake_decel']<=t+dt:
                    pending_transition=('stop',v/c['brake_decel']-t)
            elif speed and not (hop and jump and self.hop_age is not None):
                self.vel[:2]*=velocity(speed,0,dt,c)/speed
            if jump:
                self.double_available=True
                self.after_kick=False
                self.events=('jump',)
                if 'air_response' in c:self.air_age=dt
            if jump:
                gap=dynamics5.timed_gap(c,self.hop_age,self.flight_clock,jump_offset,self.feet[2])
                self.vel[2]=dynamics5.takeoff(c,from_slide or bool(hop and landing),gap)
                self.flight_clock=None if jump_offset is None else [-jump_offset,self.vel[2],self.feet[2]]
                self.hop_age=None
            else:self.vel[2]=0
            self.wall_age=0.
        elif not wall:
            self.wall_age=0.
            if self.detach_state is not None:
                age,normal=self.detach_state
                action=detach_clock13.classify(age,bool(pressed),jump_offset,detach['window'],self.double_available)
                self.detach_state=None if pressed or age>=detach['window']+dt else (age+dt,normal)
                if action=='kick':
                    tangent=np.cross(Z,normal)[:2]
                    impulse=math.copysign(c['kick_along'],self.vel[:2]@tangent)
                    self.vel[:2]+=impulse*tangent+c['kick_out']*normal[:2]
                    self.vel[2]=min(c['kick_up'],self.vel[2]+detach['vertical_cap'])
                    self.events+=('kick',)
                    self.after_kick=True
                    self.flight_clock=None
                    self.air_age=None
                    pressed=False
            second=pressed and self.double_available and 'double_up' in c
            if (second and self.after_kick and self.air_age is None and c.get('kick_double_drive')
                    and view_pitch==0 and direction[0]>0 and not direction[1] and not crouch and not stim_motion):
                speed=np.linalg.norm(self.vel[:2])
                response=c['air_response']
                if speed>0 and self.vel[:2]@wish>=speed*response['minimum_cos']:
                    self.vel[:2]+=response['jump_drive']*(wish-self.vel[:2]/speed)
            if self.air_age is not None:
                if view_yaw is not None and s5 and not second:
                    impulse=dynamics6.slide_lurch(c,self.vel[:2],wish,self.air_age) if (
                        side_edge and was_low and self.hull_low and wall_side is None) else None
                    if (impulse is None and air_sub_cfg is not None
                            and air_sub_cfg.get('standing_lurch',True)
                            and side_edge and not was_low and not self.hull_low and wall_side is None):
                        impulse=substep11.standing_air_lurch(self.vel[:2],wish,c,self.air_age)
                    if impulse is not None:
                        horizontal=impulse
                        event='lurch'
                        self._air_sub=None
                        self.vel[:2]=horizontal
                    elif air_sub_cfg is not None and self._input_log:
                        ymode=air_sub_cfg.get('yaw_mode','hold')
                        sched_cls=substep11.PlannedInputSchedule if ymode=='linear' else substep11.CausalInputSchedule
                        sched=sched_cls(
                            self._input_log,delay=air_sub_cfg.get('input_delay',0.),
                            yaw_mode=ymode,
                            pre_direction=self._pre_input[0],pre_yaw=self._pre_input[1])
                        disp_xy,v_end_xy,turned,self._air_sub=substep11.air_steer_substep(
                            self.vel[:2],dt,c,sched.sample,step_t0,state=self._air_sub)
                        self.vel[:2]=disp_xy/dt
                        terminal=v_end_xy
                        event='turn' if turned else None
                    else:
                        horizontal=dynamics5.steer(self.vel[:2],wish,dt,s5)
                        event='turn' if np.linalg.norm(horizontal-self.vel[:2])>1e-6 else None
                        self.vel[:2]=horizontal
                else:
                    horizontal,event=dynamics4.air_velocity(self.vel[:2],wish,c,self.air_age,second)
                    self._air_sub=None
                    self.vel[:2]=horizontal
                if event:self.events=(event,)
                self.air_age=None if second else self.air_age+dt
            if second:
                self.after_kick=False
                self.flight_clock=None
                self._air_sub=None
                self.vel[2]=c['double_up']
                self.double_available=False
                self.events=('double',)
        if grounded and not jump and not mag and np.linalg.norm(self.vel[:2])==0:
            self.ground_transition=pending_transition
            self.vel[:]=0
            self.braking=None
            return self.feet.copy(),self.vel.copy()
        following=grade and not jump
        if following:
            gravity=0.
            self.vel[2]=-self.vel[:2]@floor[1][:2]/floor[1][2]
        self.vel[2]-=gravity*dt/2
        if (self.wall_normal is not None and not jump and not self.turning and
                (view_pitch==0 or pitched or level is not None) and not crouch and previous is not None):
            delta=dynamics6.follow_ledge(self,h,self.vel*dt,self.wall_normal)
            if delta is not None:
                self.feet+=delta
                self.events+=('wall_ledge',)
        if expiry_legs is not None:
            def cast(p,d):
                return self.geo.trace(p+Z*h[2],d,h-skin,self.mode)
            hits=0
            grounded_early=False
            cancel_kick=bool(detach and detach.get('ground_cancels_kick',False) and 'kick' in self.events)
            for leg_index,leg in enumerate(expiry_legs):
                if grounded_early and cancel_kick and leg_index==len(expiry_legs)-1:
                    tail_dt=max(0.,dt-float(self.wall_transition.get('kick_time',dt)))
                    jump_vel=np.array([self.vel[0],self.vel[1],c['jump']],dtype=float)
                    jump_leg=(jump_vel*tail_dt-.5*Z*c['gravity']*tail_dt**2,
                              jump_vel-Z*c['gravity']*tail_dt)
                    self.feet,self.vel,count,_=segments15.advance_detailed(self.feet,[jump_leg],cast,skin)
                    hits+=count
                    self.events=tuple(ev for ev in self.events if ev!='kick')+('jump',)
                    self.after_kick=False
                    self.detach_state=None
                    self.double_available=True
                    self.wall_transition['kick_cancelled_by_ground']=True
                    break
                self.feet,self.vel,count,normals=segments15.advance_detailed(self.feet,[leg],cast,skin)
                hits+=count
                if leg_index==0:
                    self.wall_transition['contact_feet']=self.feet.copy()
                    self.wall_transition['contact_vel']=self.vel.copy()
                if count and leg_index<len(expiry_legs)-1:
                    self.wall_transition['interrupted_before_last_leg']=True
                    if any(n[2]>=c['floor_z'] for n in normals):
                        grounded_early=True
                        self.wall_transition['grounded_before_last_leg']=True
            self.wall_transition['sweep_contacts']=hits
            return self.feet.copy(), self.vel.copy()
        left=dt
        vz_leg=vz_step_start
        for _ in range(4):
            d=self.vel*left
            hit=self.geo.trace(self.feet+Z*h[2],d,h-skin,self.mode)
            if not hit:
                self.feet+=d
                break
            t,n=hit[:2]
            # Preserve the first walkable impact even when velocity projection
            # on an uphill face leaves a positive vertical component.
            if (self.floor_touch is None and not grounded and self.vel[2]<0
                    and n[2]>=c['floor_z'] and self.vel@n<0):
                self.floor_touch=dict(time=dt-left+left*t,normal=n.copy(),
                                     at=self.feet+d*t,approach=self.vel.copy())
            if s5 and grounded and not jump and (abs(n[2])<1e-6 or c['floor_z']<=n[2]<c['slide_floor_z']):
                raised=dynamics5.step_up(self,d,h)
                if raised is not None:
                    self.feet[:]=raised
                    self.vel[2]=0.
                    gravity=0.
                    self.events+=('step_up',)
                    break
            if s5 and grounded and not jump and abs(n[2])<1e-6:
                if self.last_impact is None:
                    self.last_impact=dict(time=dt-left+left*t,normal=n.copy(),at=self.feet+d*t,
                                          approach=self.vel.copy(),tangent=self.vel-(self.vel@n)*n)
                    self.events+=('impact',)
                    if mag and not crouch and not self.in_slide and self.vel@n<0:
                        parallel=self.vel[:2]-(self.vel@n)*n[:2]
                        # Only apply on approach, not on every tick of sustained contact.
                        along=np.linalg.norm(parallel)
                        speed=np.linalg.norm(self.vel[:2])
                        angle=math.degrees(math.atan2(along,-self.vel@n))
                        max_angle=c['wall_glide'][3] if 'wall_glide' in c else 42.1
                        if (sprint and prior_impact is None and abs(speed-c['sprint'])<=1
                                and 24.9<=angle<=max_angle and along<c['sprint']):
                            boosted=min(c['sprint'],along*s5['tangent_scale'])
                            self.vel[:2]+=(boosted/along-1)*parallel
                        elif (sprint and prior_impact is not None and 'wall_glide' in c
                                and n@prior_impact['normal']>.99999 and wish@n[:2]<0):
                            lo,hi,steep,end=c['wall_glide']
                            axis=wish-(wish@n[:2])*n[:2]
                            length=np.linalg.norm(axis)
                            incidence=math.degrees(math.atan2(length,-wish@n[:2]))
                            sustained=c['sprint']*length-c['accel']*dt<=along<=c['sprint']+1
                            if sustained and lo<=incidence<=hi and axis@parallel>0:
                                self.vel[:2]=c['sprint']*s5['tangent_scale']*axis
                            elif sustained and steep<=incidence<=end and axis@parallel>0:
                                self.vel[:2]=c['sprint']*axis/length
            if n[2]<.999:self.flight_clock=None
            # Candidate mid-step wall entry: transition at exact contact instant instead
            # of sliding in freefall until the next 60 Hz tick.
            if (wall_sub_cfg is not None and wall_sub_cfg.get('midstep_entry',True)
                    and wall is None and not grounded and wall_side is not None
                    and self.wall_normal is None and abs(n[2])<=c['wall_normal_z']
                    and self.vel@n<-1e-6):
                side_vec=np.array(wall_side,float)
                side_vec[2]=0.
                kicked_same=(self.kicked_from is not None and n@self.kicked_from>.98)
                if np.linalg.norm(side_vec)>0 and n[:2]@side_vec[:2]<0 and not kicked_same:
                    t_hit_abs=dt-left+left*t
                    rem=left*(1-t)
                    vz_hit=vz_leg-gravity*(left*t)
                    pre_vel=np.array([self.vel[0],self.vel[1],vz_hit])
                    contact_feet=self.feet+d*t+n*skin
                    contact_vel=pre_vel-min(0.,float(pre_vel@n))*n
                    self.wall_transition=dict(
                        kind='entry',time=float(t_hit_abs),normal=n.copy(),
                        pre_feet=feet_step_start.copy(),pre_vel=pre_vel.copy(),
                        contact_feet=contact_feet.copy(),contact_vel=contact_vel.copy(),
                        wall_age=0.)
                    self.feet=contact_feet
                    self.wall_normal=n.copy()
                    self.air_age=None
                    self._air_sub=None
                    self._wall_sub=None
                    self.flight_clock=None
                    self.wall_age=0.
                    self.events+=('wall',)
                    tangent=np.cross(Z,n)
                    tangent/=np.linalg.norm(tangent)
                    along=tangent[:2]@wish
                    if c.get('wall_drive')=='tangent' and abs(along)>1e-6 and wish@n[:2]<=0:
                        along=math.copysign(1.,along)
                    wall_boost=stim_motion and abs(n[2])<1e-6 and view_pitch in (None,0) and view_yaw is not None and direction[0]>0 and not direction[1]
                    target=c['wall_speed']*along*(ability['wall_ratio'] if wall_boost else 1.)
                    self._wall_driving=abs(target)>1e-6
                    component=float(contact_vel@tangent)
                    wall_tangent=tangent[:2].copy()
                    if rem<1e-10:
                        self.vel=contact_vel
                        terminal=None
                        terminal_z=vz_hit
                        gravity=0.
                        break
                    tan_disp,z_disp,vt_end,vz_end,used_dt,_,next_wstate=substep11.wall_step_substep(
                        component,vz_hit,target,rem,c,wall_age=0.,level=level,
                        pitched=pitched,view_pitch=view_pitch,turning=False,
                        vertical_wall=abs(n[2])<1e-6,state=None)
                    self.wall_age+=used_dt
                    self._wall_sub=next_wstate
                    self.vel[:2]=tangent[:2]*(tan_disp/rem)
                    self.vel[2]=z_disp/rem
                    terminal=tangent[:2]*vt_end
                    terminal_z=vz_end
                    gravity=0.
                    left=rem
                    continue
            if np.linalg.norm(n[:2])>1e-6 and not ((fast or stim_slide) and n[2]>=c['slide_floor_z']):
                self.braking=None
                self.starting=None
                if wall_tangent is None or abs(n[:2]@wall_tangent)>1e-5:
                    terminal=None
                self.in_slide=False
                turn_velocity=None
            if abs(n[2])>1e-5:
                terminal_z=None
            self.feet+=d*t+n*skin
            self.vel-=min(0,self.vel@n)*n
            if abs(n[2])>1e-5:
                vz_leg=float(self.vel[2])
            else:
                vz_leg-=gravity*(left*t)
            left*=1-t
            if left<1e-10 or np.linalg.norm(self.vel)<1e-10:
                break
        if following:self.vel[2]=0.
        if turn_velocity is not None:
            self.vel[:2]=turn_velocity
        if terminal is not None:
            self.vel[:2]=terminal
            self.ground_transition=pending_transition
        if terminal_z is not None:
            self.vel[2]=terminal_z
        self.vel[2]-=gravity*dt/2
        return self.feet.copy(),self.vel.copy()
