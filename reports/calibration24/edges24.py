"""Read-only audit of development traces. No held-out samples."""
from pathlib import Path
import sys
import math
import json

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration22'))
from precheck22 import l,checked_trials


def audit(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    result={}
    for n,batch,idx,skill in [(19,1,3,'brake'),(20,2,1,'wall_run'),(22,2,3,'wall_run')]:
        prefix=f'dev{n}b{batch}'
        job=l.build_frozen_motion_90_plan('dryrun',seed=n*1000+batch,prefix=prefix)['plans'][idx-1]
        sid=job['session']
        v=checked_trials(root/prefix/(sid+'.log'),job,prefix)['sprint_brake' if skill=='brake' else skill]
        frames=v['frames']
        a,b=l.slice_and_replay_maneuver(arena,skill,frames,v['events'])
        release=[e for e in v['events'] if e.kind=='axis' and e.fwd<=.1]
        if skill=='brake':
            up=next(e for e in release if math.hypot(*e.vel[:2])>150)
            pre=[f for f in frames if f.t<up.t and math.hypot(*f.vel[:2])>=245][-1]
            anchor=pre.t+math.dist(pre.pos[:2],up.pos[:2])/math.hypot(*pre.vel[:2])
            result[sid]=dict(releases=len(release),anchor_lead_ms=1000*(up.t-anchor),
                moves_after_release=sum(f.fwd>.1 or abs(f.right)>.1 for f in frames if f.t>up.t),
                axis_repress=sum(e.kind=='axis' and e.fwd>.1 for e in v['events'] if e.t>up.t),
                max_frame_interval=max(g.t-f.t for f,g in zip(frames,frames[1:])),
                stop_samples=[[s.t, math.hypot(*s.vel[:2]),math.dist(a[0].pos[:2],s.pos[:2])] for s in a],
                release_speed=math.hypot(*up.vel[:2]))
        else:
            samples=[]
            for f in a:
                s=min(b,key=lambda p:abs(p.t-f.t))
                if abs(s.t-f.t)>.00005:
                    raise ValueError('unmatched frame')
                samples.append([f.t,f.pos[2]-a[0].pos[2],s.pos[2]-b[0].pos[2],
                                s.pos[2]-f.pos[2],s.vel[2]-f.vel[2]])
            i=max(range(len(samples)),key=lambda k:samples[k][1])
            result[sid]=dict(samples=samples,real_sampled_peak=i,
                descent_delta=samples[-1][3]-samples[i][3],
                last_interval_delta=samples[-1][3]-samples[-2][3])
    return result


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),allow_nan=False,indent=1))
