from training.angel_city_league import (Geometry, FactorizedMLPPolicy, VAL_SECTOR,
    BLIND_SECTOR, mine_reachable_sector_routes, rollout_episode, compute_wall_priority_time,
    MOTION_CONFIG, _file_sha256)
from pathlib import Path
import json,sys
from statistics import mean

def main(root,models):
    geo=Geometry(root)
    result={"physics":_file_sha256(MOTION_CONFIG),"models":{}}
    for sector, bounds, count, offset in (("val_long",VAL_SECTOR,8,202),("blind_east_long",BLIND_SECTOR,10,303)):
        routes=mine_reachable_sector_routes(geo,sector_name=sector,x_min=bounds[0],x_max=bounds[1],
            target_count=count,waypoints_per_route=4,seed=20270301+offset,max_attempts=260,time_limit=30.)
        if len(routes)!=count:
            raise ValueError("route count")
        for name in ("long","wall"):
            path=models/f"pilot_{name}_champion_v1.npz"
            policy=FactorizedMLPPolicy.load_npz(path)
            record=result["models"].setdefault(name,dict(sha256=_file_sha256(path)))
            rows=[]
            for _,bundle,seed in routes:
                episode,_,_,_=rollout_episode(bundle,lambda obs:policy.act(obs,deterministic=True)[0],
                    seed=seed,max_decisions=610)
                reward=compute_wall_priority_time(episode,time_limit=30.)
                rows.append(dict(completed=bool(episode["completed"]),fell=bool(episode["fell"]),
                    seconds=float(episode["elapsed_s"]),effective=float(reward["effective_time_s"]),
                    wall=float(episode["wall_total_disp_hu"]),longest=float(episode["wall_max_disp_hu"]),
                    sustained=bool(episode["wall_segments_sustained"])))
            record[sector]=rows
            print(name,sector,sum(r["completed"] for r in rows),sum(r["sustained"] for r in rows),
                  *[round(mean(r[k] for r in rows),3) for k in ("seconds","effective","wall")],flush=True)
    Path("audit31.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf8")

if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
