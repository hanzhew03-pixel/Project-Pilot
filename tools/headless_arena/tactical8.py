"""Private MP tactical timings, seconds since accepted activation. No automatic use."""
import math

def validate(c):
    if 'combat_tactical' not in c:return
    r=c['combat_tactical']
    keys={'duration','speed_time','sprint_ratio','regen_ratio','ready_time'}
    if type(r)==dict and 'wall_ratio' in r:
        keys.update(('wall_ratio','slide_low','slide_decay'))
        if not ('flat_slide' in c and 'series' in c and all(type(r.get(f)) in (float,int) for f in keys)
                and 1<r['wall_ratio']<3 and c['sprint']<r['slide_low']<c['sprint']*r['sprint_ratio']
                and 0<r['slide_decay']<2):
            raise ValueError('stim traversal')
    if not (type(r)==dict and r.get('primary')=='stim' and set(r)==keys|{'primary'}
            and all(type(r[k]) in (int,float) and math.isfinite(r[k]) for k in keys)
            and 0<r['duration']<=r['speed_time']<r['ready_time'] and
            1<r['sprint_ratio']<3 and 1<=r['regen_ratio']<=5):
        raise ValueError('invalid combat tactical')

class Tactical:
    def __init__(self):
        self.age=None
        self.held=False
        self.triggered=False

    def active(self,c,key):
        return self.age is not None and self.age+1e-9<c[key]

    def heal_tick(self,c,amount):
        # Caller owns health, healing eligibility, tick cadence and clamping.
        return amount*(c['regen_ratio'] if self.active(c,'duration') else 1.)

    def step(self,c,pressed,dt):
        self.triggered=False
        if self.age is not None:
            self.age+=dt
            if not self.active(c,'ready_time'):self.age=None
        if pressed and not self.held and self.age is None:
            self.age=0.
            self.triggered=True
        self.held=pressed
        return self.active(c,'speed_time')
