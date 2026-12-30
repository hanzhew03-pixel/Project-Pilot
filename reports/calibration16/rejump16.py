"""Diagnostic impulse comparison: game callback is pre-impulse and sim is post-step."""
from pathlib import Path
import math
import sys
from replay16 import l,expected,verified_sources


def boundaries(samples,simulated):
    kick=next((i for i,q in enumerate(samples) if "kick" in q.events),None)
    if kick is None:raise ValueError("missing kick")
    land=next((i for i in range(kick+1,len(samples))
               if l.gx._is_floor_grounded(samples[i])),None)
    if land is None:raise ValueError("missing floor")
    j=next((i for i in range(land,len(samples)) if "jump" in samples[i].events),None)
    if j is None:raise ValueError("missing jump callback")
    before=j-1 if simulated else j
    after=before+1
    if before<land or after>=len(samples):raise ValueError("unresolved event ordering")
    pre,post=samples[before],samples[after]
    if simulated and not l.gx._is_floor_grounded(pre):
        raise ValueError("sim frame before launch is airborne")
    if post.vel[2]<=0 or post.grounded or post.wall_normal is not None:
        raise ValueError("missing ascending sample")
    if not simulated and abs(pre.vel[2])>1:
        raise ValueError("not a pre-impulse callback")
    v0,v1=(math.hypot(*s.vel[:2]) for s in (pre,post))
    return v0,v1,v0-v1,post.t-pre.t


def audit(path):
    run="dryrun_v2_s"
    [(count,data)]=verified_sources([(path,expected("stim"),run)])
    print("source frames",count)
    trials=l.parse_m90_log("PP_M90 "+" ".join(p) for p in data)
    e=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    for tid,slot in expected("stim"):
        v=trials[run,tid]
        pair=l.slice_and_replay_stim_trial(e,v["frames"],v["events"],with_stim=slot=="stim_yes")
        for i,samples in enumerate(pair):
            try:
                values=boundaries(samples,i==1)
                print(slot,("game","sim")[i],*(round(x,5) for x in values))
            except ValueError as err:
                print(slot,("game","sim")[i],"unverified",str(err))


if __name__=="__main__":
    audit(Path(sys.argv[1]))
