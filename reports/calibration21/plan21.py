def build(lgr,prefix):
    batch=int(prefix[-1])
    assert batch in (1,2,3)
    jobs=lgr.build_frozen_motion_90_plan('dryrun',seed=21000+batch,prefix=prefix)['plans'][:12]
    for i,j in enumerate(jobs):
        j['order']=['wall_run','freefall'] if (i//2+batch)%2 else ['freefall','wall_run']
        w=j['trials']['wall_run']
        w['wall_hold_s']=(.45,.62,.79)[i//4]
        scale=(.95,1.,1.05)[(i//2+batch-1)%3]
        w['launch_vel'][:2]=[round(x*scale,4) for x in w['launch_vel'][:2]]
    return jobs
