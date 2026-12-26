"""Mixed-cadence, structure-only rollouts. All actions are local simulation inputs."""
from array import array
from dataclasses import dataclass,replace
from types import MappingProxyType
from typing import Mapping
from tools.breakwater import Map,controller
from tools.cadence import SUPPORTED_HZ
from tools.parkour import Keys
from tools.pilot_sim import HZ
from tools.roof_drill import PROFILES


SCHEMA="breakwater-observation-1"
COLUMNS=("goal_forward","goal_right","goal_up","vel_forward","vel_right","vel_up",
         "speed","can_stand","grounded","crouched","sliding","wall","air_jump","grace",
         "pitch","depth_left","depth_forward","depth_right","low","high","floor")


def features(obs):
    return (*obs["goal"],*obs["velocity"],obs["speed"],obs["can_stand"],obs["grounded"],
            obs["crouched"],obs["sliding"],obs["wall"],obs["air_jump"],obs["grace"],
            obs["pitch"],*obs["depth"],obs["low"],obs["high"],obs["floor"])


@dataclass(frozen=True)
class Lane:
    route:str
    reverse:bool=False
    profile:str="public"
    hz:int=20
    yaw:int=0
    floor_distance:int=54

    def __post_init__(self):
        if (type(self.route) is not str or not self.route or type(self.reverse) is not bool or
                type(self.profile) is not str or self.profile not in PROFILES or
                type(self.hz) is not int or self.hz not in SUPPORTED_HZ or
                type(self.yaw) is not int or abs(self.yaw)>180 or
                type(self.floor_distance) is not int or not 1<=self.floor_distance<=64):
            raise ValueError("invalid lane")


@dataclass(frozen=True)
class Frame:
    episode:int
    tick:int
    obs:Mapping
    due:bool=True
    end:str=""
    ticks:int=0
    reward:float=0.
    events:tuple=()
    terminal:bool=False
    gates:int=0


class Batch:
    """Advance to the next decision boundary. Finished lanes are inert until reset."""
    def __init__(self,lanes,city=None):
        self.lanes=tuple(lanes)
        self.city=city if city is not None else Map()
        if not self.lanes or any(type(l) is not Lane or (l.route,l.reverse) not in self.city.trials
                                 for l in self.lanes):
            raise ValueError("expected at least one valid lane")
        self._envs=[]
        self._yaw=[]
        self._left=[0]*len(self.lanes)
        self._held=[None]*len(self.lanes)
        frames=[]
        for l in self.lanes:
            env,yaw=self.city.runner(l.route,l.reverse,physics=PROFILES[l.profile],
                                     floor_distance=l.floor_distance)
            self._envs.append(env)
            self._yaw.append(yaw+l.yaw)
            frames.append(Frame(0,0,MappingProxyType(env.reset(yaw+l.yaw))))
        self._frames=tuple(frames)
        self.elapsed=0

    @property
    def frames(self):
        return self._frames

    @property
    def finished(self):
        return all(f.end for f in self.frames)

    def inputs(self):
        """Return decision lane IDs and owned contiguous native float rows in that order."""
        indices=tuple(i for i,f in enumerate(self.frames) if f.due)
        data=array("f")
        for i in indices:
            data.extend(features(self.frames[i].obs))
        return indices,data

    def reset(self,indices):
        ids=tuple(indices)
        if (any(type(i) is not int or not 0<=i<len(self.lanes) or not self.frames[i].end for i in ids)
                or len(set(ids))!=len(ids)):
            raise ValueError("only distinct finished lanes can reset")
        frames=list(self.frames)
        for i in ids:
            self._left[i]=0
            self._held[i]=None
            obs=MappingProxyType(self._envs[i].reset(self._yaw[i]))
            frames[i]=Frame(frames[i].episode+1,0,obs)
        self._frames=tuple(frames)
        return tuple(self.frames[i] for i in ids)

    def step(self,actions):
        actions=tuple(actions)
        if len(actions)!=len(self.lanes):
            raise ValueError("one slot per lane")
        for f,key in zip(self.frames,actions):
            if (f.due and type(key) is not Keys) or (not f.due and key is not None):
                raise ValueError("Keys only when due; otherwise None")
        if self.finished:
            raise RuntimeError("all lanes finished")
        for i,key in enumerate(actions):
            if key is not None:
                self._held[i]=key
                self._left[i]=HZ//self.lanes[i].hz
        duration=min(v for v in self._left if v>0)
        frames=[]
        longest=0
        for i,old in enumerate(self.frames):
            if old.end:
                frames.append(replace(old,ticks=0,reward=0.,events=(),terminal=False))
                continue
            env=self._envs[i]
            obs,reward,done,info=env.step(self._held[i],ticks=duration)
            taken=info["ticks"]
            longest=max(longest,taken)
            self._left[i]=0 if done else self._left[i]-taken
            frames.append(Frame(old.episode,old.tick+taken,MappingProxyType(obs),
                                not done and self._left[i]==0,info["end"],taken,reward,
                                info["events"],done,len(env.env.state.entries)))
        self.elapsed+=longest
        self._frames=tuple(frames)
        return self.frames


@dataclass(frozen=True)
class Transition:
    lane:int
    episode:int
    start:int
    stop:int
    before:Mapping
    action:Keys
    after:Mapping
    reward:float
    events:tuple
    end:str


class Decisions:
    """Use compact due-only actions. Emit each completed decision once."""
    def __init__(self,lanes,city=None):
        self._batch=Batch(lanes,city)
        self._pending={}

    @property
    def frames(self):
        return self._batch.frames

    @property
    def finished(self):
        return self._batch.finished

    def inputs(self):
        return self._batch.inputs()

    def reset(self,indices):
        return self._batch.reset(indices)

    def step(self,keys):
        ids=[i for i,f in enumerate(self.frames) if f.due]
        keys=tuple(keys)
        if self.finished:
            raise RuntimeError("all lanes finished")
        if len(keys)!=len(ids) or any(type(k) is not Keys for k in keys):
            raise ValueError("supply one Keys for each due lane in order")
        full=[None]*len(self.frames)
        for i,key in zip(ids,keys):
            full[i]=key
            self._pending[i]=(self.frames[i],key,0.,())
        completed=[]
        while True:
            latest=self._batch.step(full)
            for i,f in enumerate(latest):
                if not f.ticks:
                    continue
                start,key,total,events=self._pending[i]
                total+=f.reward
                events+=f.events
                if f.due or f.terminal:
                    completed.append(Transition(i,start.episode,start.tick,f.tick,start.obs,key,
                                                f.obs,total,events,f.end))
                    del self._pending[i]
                else:
                    self._pending[i]=(start,key,total,events)
            if self.finished or any(f.due for f in latest):
                return tuple(completed)
            # The earliest scheduled lane terminated before its next decision.
            # Remaining lanes are still holding their existing actions.
            full=[None]*len(latest)


def reference(city):
    return tuple(Lane(n,r,hz=SUPPORTED_HZ[i%len(SUPPORTED_HZ)])
                 for i,(n,r) in enumerate(city.trials))


def demo(city):
    lanes=reference(city)
    batch=Batch(lanes,city)
    episodes=[None]*len(lanes)
    decisions=[0]*len(lanes)
    calls=0
    while any(r is None for r in episodes):
        ids,values=batch.inputs()
        if len(values)!=len(COLUMNS)*len(ids):
            raise RuntimeError("bad encoding")
        actions=[None]*len(lanes)
        for i in ids:
            decisions[i]+=1
            actions[i]=controller(batch.frames[i].obs,lanes[i].hz)
        calls+=1
        for i,f in enumerate(batch.step(actions)):
            if f.terminal:
                if episodes[i] is not None:
                    raise RuntimeError("duplicate terminal")
                episodes[i]=(f.end,f.tick,f.gates)
    return dict(calls=calls,decisions=decisions,episodes=episodes,elapsed=batch.elapsed)


if __name__=="__main__":
    import json
    print(json.dumps(demo(Map())))
