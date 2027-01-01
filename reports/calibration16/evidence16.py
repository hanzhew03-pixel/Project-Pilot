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
    return decode(Path(path).read_bytes())


def decode(blob):
    # Ignore unrelated log lines and console compilation echoes.
    for raw in blob.splitlines():
        if b"[SCRIPT SV] [info] PP_M90 " not in raw:
            continue
        payload=raw.split(b"[SCRIPT SV] [info] PP_M90 ",1)[1].decode("utf8").split()
        if len(payload)<3:
            raise ValueError("short runtime line")
        yield payload


def check_log(path,expected,run_id):
    return validate(list(events(path)),expected,run_id)


def validate(records,expected,run_id):
    markers=[]
    active=None
    counts=Counter()
    widths={'PRE':4,'T':6,'F':22,'A':12,'E':11}
    last={}
    prepared=set()
    for p in records:
        kind,run,tid=p[:3]
        if widths.get(kind)!=len(p):
            raise ValueError("partial or unknown runtime line")
        if run!=run_id:
            raise ValueError("mixed sources")
        if kind=="PRE":
            idx=len(markers)//2
            if active or tid in prepared or idx>=len(expected) or (tid,p[3])!=expected[idx]:
                raise ValueError("unexpected preamble")
            prepared.add(tid)
        elif kind=="T":
            if len(p)!=6:raise ValueError("invalid boundary")
            markers.append((run,tid,p[3],p[4],float(p[5])))
            if p[4]=="end" and last.get(tid,-1)>float(p[5])+1e-6:
                raise ValueError("frame beyond end")
            active=tid if p[4]=="start" else None
        elif tid!=active:
            raise ValueError("record outside trial")
        elif kind=="F":
            seq=int(p[3])
            if seq!=counts[tid]+1 or not all(math.isfinite(float(v)) for v in p[4:]):
                raise ValueError("frame gap or nonfinite data")
            if any(x not in ('0','1') for x in p[15:]):
                raise ValueError("invalid flag")
            if float(p[4])<=last.get(tid,-1) or float(p[4])<markers[-1][4]-1e-6:
                raise ValueError("frame clock regression")
            last[tid]=float(p[4])
            counts[tid]+=1
        elif kind in ("A","E"):
            # Callback times and visual frames are different clock domains.
            values=p[4:] if kind=="E" else p[3:]
            if not all(math.isfinite(float(v)) for v in values):
                raise ValueError("nonfinite event")
    check_source(markers,expected,run_id)
    if any(counts[t]<4 for t,_ in expected):
        raise ValueError("insufficient frames")
    return sum(counts.values())


def verified_sources(sources):
    """Accept complete, distinct runs only. Yield nothing until all have passed."""
    runs=set()
    trials=set()
    outputs=[]
    for path,expected,run_id in sources:
        if run_id in runs or any(t in trials for t,_ in expected):
            raise ValueError("reused run or trial ID")
        records=list(events(path))
        count=validate(records,expected,run_id)
        runs.add(run_id)
        trials.update(t for t,_ in expected)
        outputs.append((count,records))
    if not outputs:
        raise ValueError("no evidence")
    return outputs
