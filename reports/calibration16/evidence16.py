"""Audit source boundaries before parsing. No game input or evidence rewrites."""
import math
from pathlib import Path
from collections import Counter


def _name(x):
    return type(x) is str and bool(x.strip()) and not any(c.isspace() for c in x)


def check_source(markers,expected,run_id):
    if not _name(run_id) or not isinstance(expected,list) or not expected:
        raise ValueError("missing run or expectations")
    if not isinstance(markers,list) or len(markers)!=2*len(expected):
        raise ValueError("incomplete or duplicated trial")
    seen=set()
    prev=-1.
    for i,pair in enumerate(expected):
        if not isinstance(pair,tuple) or len(pair)!=2 or not all(map(_name,pair)) or pair[0] in seen:
            raise ValueError("invalid expected trial")
        seen.add(pair[0])
        for j,phase in enumerate(("start","end")):
            marker=markers[2*i+j]
            if not isinstance(marker,tuple) or len(marker)!=5 or marker[:4]!=(run_id,*pair,phase):
                raise ValueError("wrong run, trial, skill or phase")
            t=marker[4]
            if type(t) not in (float,int) or (type(t) is float and not math.isfinite(t)) or t<0 or t<=prev:
                raise ValueError("invalid event clock")
            prev=t


def events(path):
    # Ignore unrelated log lines and console compilation echoes.
    for raw in Path(path).read_bytes().splitlines():
        if b"[SCRIPT SV] [info] PP_M90 " not in raw:
            continue
        payload=raw.split(b"[SCRIPT SV] [info] PP_M90 ",1)[1].decode("utf8").split()
        if len(payload)<3:
            raise ValueError("short runtime line")
        yield payload


def check_log(path,expected,run_id):
    markers=[]
    active=None
    counts=Counter()
    widths={'PRE':4,'T':6,'F':22,'A':12,'E':11}
    last={}
    for p in events(path):
        kind,run,tid=p[:3]
        if widths.get(kind)!=len(p):
            raise ValueError("partial or unknown runtime line")
        if run!=run_id:
            raise ValueError("mixed sources")
        if kind=="PRE":
            idx=len(markers)//2
            if active or idx>=len(expected) or (tid,p[3])!=expected[idx]:
                raise ValueError("unexpected preamble")
        elif kind=="T":
            if len(p)!=6:raise ValueError("invalid boundary")
            markers.append((run,tid,p[3],p[4],float(p[5])))
            active=tid if p[4]=="start" else None
        elif tid!=active:
            raise ValueError("record outside trial")
        elif kind=="F":
            seq=int(p[3])
            if seq!=counts[tid]+1 or not all(math.isfinite(float(v)) for v in p[4:]):
                raise ValueError("frame gap or nonfinite data")
            if float(p[4])<=last.get(tid,-1):
                raise ValueError("frame clock regression")
            last[tid]=float(p[4])
            counts[tid]+=1
    check_source(markers,expected,run_id)
    if any(counts[t]<4 for t,_ in expected):
        raise ValueError("insufficient frames")
    return sum(counts.values())
