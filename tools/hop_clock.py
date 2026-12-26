"""Fixed launch, then sampled ground feedback for four consecutive hops."""
import csv
import sys
from tools.breakwater import Map
from tools.cadence import SUPPORTED_HZ,schedule
from tools.momentum_lab import launch
from tools.pilot_sim import Action,HZ
from tools.roof_drill import PROFILES


def run(scene,profile,hz,phase,duck=True,miss=False,guard=False):
    """miss discards the first grounded decision of each transfer."""
    if any(type(x) is not bool for x in (duck,miss,guard)):
        raise TypeError("boolean switches required")
    if guard and not duck:
        raise ValueError("guard requires a slide policy")
    requests=set(schedule(hz,phase,420))
    env,_=launch(scene,PROFILES[profile],True)
    rows=[]
    action=Action(crouch=duck)
    arrival=None
    dropped=False
    while env.state.tick<420:
        before=env.state
        if before.tick in requests:
            if before.grounded and miss and not dropped:
                dropped=True
            else:
                # On this open straight only, arm a run before the next landing.
                # Never cancel an active slide as it passes below entry speed.
                run_in=guard and (not action.crouch if before.grounded else before.speed<265)
                action=Action(forward=int(run_in),crouch=duck and not run_in,jump=before.grounded)
        s=env.step(action)
        if s.end or any(e in s.events for e in ("air_jump","wall_jump")):
            raise ValueError("invalid flight")
        if "land" in s.events:
            arrival=s
            dropped=False
        if "jump" in s.events:
            if arrival is None or not before.grounded:
                raise ValueError("missing landing")
            rows.append(dict(profile=profile,hz=hz,phase=phase,duck=duck,miss=miss,
                             hop=len(rows)+1,land=arrival.tick,jump=s.tick,
                             wait=before.tick-arrival.tick,slide="slide_jump" in s.events,
                             incoming=arrival.speed,outgoing=s.speed,guard=guard,run_in=bool(action.forward)))
            arrival=None
            if len(rows)==4:
                return rows
    raise ValueError("incomplete transfers")


def matrix(guard=False):
    scene=Map()
    for profile in PROFILES:
        for hz in SUPPORTED_HZ:
            for phase in range(HZ//hz):
                for duck in ((True,) if guard else (True,False)):
                    for miss in (False,True):
                        yield from run(scene,profile,hz,phase,duck,miss,guard)


if __name__=="__main__":
    writer=None
    for row in (*matrix(),*matrix(True)):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
