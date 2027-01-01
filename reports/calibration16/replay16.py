"""Read only original server evidence. Never combine duplicate run IDs."""
from pathlib import Path
import argparse
import sys

SRC=Path(__file__).resolve().parents[2]/"tools/headless_arena"
sys.path.insert(0,str(SRC))
import live_gate_runner11 as l
from evidence16 import verified_sources


def expected(mode):
    if mode=="motion":
        plans=l.build_frozen_motion_90_plan("dryrun",seed=77777,prefix="dryrun_v2")["plans"][:3]
        return [(p['session']+'_t'+str(i),s) for p in plans for i,s in enumerate(p['order'])]
    return [('dryrun_v2_stim01_'+s,s) for s in ('stim_no','stim_yes')]


def replay(path,mode):
    run="dryrun_v2_"+mode[0]
    exp=expected(mode)
    [(frames,records)]=verified_sources([(path,exp,run)])
    trials=l.parse_m90_log("PP_M90 "+" ".join(p) for p in records)
    print("verified boundaries",len(exp),"frames",frames)
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    if mode=='motion':
        for start in (0,9,18):
            by={slot:trials[run,tid] for tid,slot in exp[start:start+9]}
            if set(by)!=set(l.TRIAL_SLOTS):raise ValueError("incomplete trial set")
            values={}
            for skill,fn in l.gx.EXTRACTORS.items():
                v=by["sprint_brake" if skill in ("sprint","brake") else skill]
                try:
                    a,b=l.slice_and_replay_maneuver(arena,skill,v['frames'],v['events'])
                    item=l.gx.pair_with_direction_check(fn(a),fn(b))
                    values[skill]=round(item['score'],6) if item['event_match'] and item['direction_ok'] else 0.
                except ValueError as err:
                    print(skill,str(err))
                    values[skill]=None
            print("excluded",start//9+1,values)
        return
    metrics=[]
    for tid,slot in exp:
        v=trials[run,tid]
        on=slot=="stim_yes"
        traces=l.slice_and_replay_stim_trial(arena,v["frames"],v["events"],with_stim=on)
        for side,q in zip(('real','sim'),traces):
            try:
                m=l.sg.extract_stim_rejump_combo(q,with_stim=on)
                print(slot,side,"exit",round(m.wall_exit_speed,3),"postjump",round(m.next_air_speed,3),"cap_exceeded",m.exceeded_safety_cap)
                metrics.append(m)
            except ValueError as err:
                print(slot,side,"invalid",str(err))
    if len(metrics)!=4:raise ValueError("incomplete excluded pair")
    print("excluded pair",l.sg.evaluate_paired_stim_session(*metrics)["joint_pass"])


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("motion","stim"))
    ap.add_argument("source",type=Path)
    args=ap.parse_args()
    replay(args.source,args.mode)
