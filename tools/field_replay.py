"""Portable synthetic action and observation replays. No model or client required."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from struct import Struct
from zlib import crc32
from tools.check_observations import unique
from tools.field_batch import Lane,Keys,Decisions,Map,PROFILES,controller,reference
from tools.field_codec import encode
from tools.pilot_sim import HZ
from tools.urban_arena import LIMIT

MAGIC=b"BWR1"
HEADER=Struct("<4sHH")
# Physical steps taken, key mask, outcome, yaw, pitch, reward, event count.
ACTION=Struct("<BBBddfB")
CHECK=Struct("<I")
OUTCOMES=("","finish","fall","timeout")
EVENTS=("jump","air_jump","land","slide_start","slide_boost","slide_jump",
        "wall_start","wall_jump","wall_end")
MAX_FILE=1024*1024
OBS_BYTES=84


def pack_keys(key):
    return sum(1<<i for i,v in enumerate((key.w,key.a,key.s,key.d,key.jump,key.duck)) if v)


def record(lane,transitions):
    meta=json.dumps(asdict(lane),sort_keys=True,separators=(",",":")).encode("utf-8")
    if not 1<=len(transitions)<=LIMIT or len(meta)>1024:
        raise ValueError("invalid replay size")
    payload=bytearray(HEADER.pack(MAGIC,len(meta),len(transitions)))
    payload.extend(meta)
    payload.extend(encode(transitions[0].before))
    tick=0
    for i,t in enumerate(transitions):
        if (t.start!=tick or not 1<=t.stop-tick<=HZ//lane.hz or t.stop>LIMIT
                or bool(t.end)!=(i==len(transitions)-1) or t.episode!=transitions[0].episode
                or t.lane!=transitions[0].lane or (i and t.before!=transitions[i-1].after)):
            raise ValueError("discontinuous episode")
        tick=t.stop
        payload.extend(ACTION.pack(t.stop-t.start,pack_keys(t.action),OUTCOMES.index(t.end),
                                   t.action.yaw,t.action.pitch,t.reward,len(t.events)))
        payload.extend(EVENTS.index(e) for e in t.events)
        payload.extend(encode(t.after))
    if len(payload)+CHECK.size>MAX_FILE:
        raise ValueError("replay too large")
    return bytes(payload)+CHECK.pack(crc32(payload))


def verify(blob,city):
    if type(blob) is not bytes or not HEADER.size+CHECK.size<=len(blob)<=MAX_FILE:
        raise ValueError("invalid file size")
    data=memoryview(blob)[:-CHECK.size]
    if crc32(data)!=CHECK.unpack_from(blob,len(data))[0]:
        raise ValueError("bad checksum")
    cursor=0
    def take(n):
        nonlocal cursor
        if cursor+n>len(data):
            raise ValueError("incomplete record")
        cursor+=n
        return data[cursor-n:cursor]
    magic,size,count=HEADER.unpack(take(HEADER.size))
    if magic!=MAGIC or not 1<=size<=1024 or not 1<=count<=LIMIT:
        raise ValueError("invalid header")
    try:
        meta=json.loads(bytes(take(size)).decode("utf8"),object_pairs_hook=unique)
        if not isinstance(meta,dict) or set(meta)!=set(Lane.__dataclass_fields__):
            raise ValueError("unknown metadata")
        lane=Lane(**meta)
    except (ValueError,TypeError,RecursionError) as exc:
        raise ValueError("invalid lane") from exc
    if (lane.route,lane.reverse) not in city.trials:
        raise ValueError("missing route")
    sim,yaw=city.runner(lane.route,lane.reverse,physics=PROFILES[lane.profile],
                        floor_distance=lane.floor_distance)
    if encode(sim.reset(yaw+lane.yaw))!=take(OBS_BYTES):
        raise ValueError("initial observation mismatch")
    for i in range(count):
        ticks,mask,end,yaw,pitch,score,n=ACTION.unpack(take(ACTION.size))
        if mask>=64 or end>=len(OUTCOMES) or bool(end)!=(i==count-1):
            raise ValueError(f"invalid action at {i}")
        keys=Keys(*(bool(mask&(1<<j)) for j in range(6)),yaw=yaw,pitch=pitch)
        events=bytes(take(n))
        obs,reward,done,info=sim.step(keys,ticks=HZ//lane.hz)
        if (ticks!=info["ticks"] or OUTCOMES[end]!=info["end"] or done!=bool(end)
                or events!=bytes(EVENTS.index(e) for e in info["events"])
                or Struct("<f").pack(reward)!=Struct("<f").pack(score)
                or encode(obs)!=take(OBS_BYTES)):
            raise ValueError(f"replay diverged at decision {i}")
    if cursor!=len(data):
        raise ValueError("trailing data")
    state=sim.env.state
    return dict(route=lane.route,reverse=lane.reverse,hz=lane.hz,profile=lane.profile,
                decisions=count,ticks=state.tick,end=state.end,bytes=len(blob))


def collect(lanes,city):
    group=Decisions(lanes,city)
    rows=[[] for _ in lanes]
    while not group.finished:
        ids,_=group.inputs()
        actions=[controller(group.frames[i].obs,lanes[i].hz) for i in ids]
        for t in group.step(actions):
            rows[t.lane].append(t)
    return [record(lane,r) for lane,r in zip(lanes,rows,strict=True)]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    options=p.add_mutually_exclusive_group(required=True)
    options.add_argument("--write",type=Path,help="new directory for the 20 synthetic runs")
    options.add_argument("--verify",type=Path,nargs="+",help="one or more BWR1 files")
    args=p.parse_args()
    city=Map()
    if args.write:
        blobs=collect(reference(city),city)
        results=[verify(blob,city) for blob in blobs]
        args.write.mkdir()
        for i,(blob,result) in enumerate(zip(blobs,results,strict=True)):
            with (args.write/f"route-{i:02d}.bwr").open("xb") as f:
                f.write(blob)
            print(json.dumps(result))
    else:
        for path in args.verify:
            if not path.is_file():
                p.error("expected regular files")
            with path.open("rb") as f:
                print(json.dumps(verify(f.read(MAX_FILE+1),city)))
