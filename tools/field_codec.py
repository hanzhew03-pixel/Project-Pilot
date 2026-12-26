"""Little-endian numeric observation records for offline Breakwater diagnostics."""
from math import isfinite
from struct import Struct
from tools.field_batch import COLUMNS,features
from tools.pilot_sim import HZ
from tools.urban_arena import MAX_SPEED

FLOATS={bits:Struct("<"+str(len(COLUMNS))+letter) for bits,letter in ((16,"e"),(32,"f"),(64,"d"))}
FLAGS=COLUMNS[7:13]


def layout(bits):
    if type(bits) is not int or bits not in FLOATS:
        raise ValueError("expected 16, 32 or 64")
    return FLOATS[bits]


def verify(row):
    if len(row)!=len(COLUMNS) or not all(isfinite(x) for x in row):
        raise ValueError("nonfinite or missing feature")
    if any(x not in (0,1) for x in row[7:13]):
        raise ValueError("invalid flag")
    if (not 0<=row[6]<=MAX_SPEED+1e-8 or not 0<=row[13]<=HZ or row[13]!=int(row[13])
            or abs(row[14])>85 or any(not 0<=v<=256 for v in row[15:])):
        raise ValueError("out-of-range observation")


def encode(obs,bits=32):
    fmt=layout(bits)
    if any(type(obs[k]) is not bool for k in FLAGS):
        raise ValueError("flags must be booleans")
    if any(len(obs[k])!=3 for k in ("velocity","goal","depth")):
        raise ValueError("vectors must have length three")
    row=features(obs)
    if any(type(x) not in (int,float) for x in row[:7]+row[13:]):
        raise ValueError("expected numbers")
    try:
        verify(row)
        return fmt.pack(*row)
    except OverflowError as exc:
        raise ValueError("out of representation range") from exc


def decode(raw,bits=32):
    fmt=layout(bits)
    if type(raw) is not bytes or len(raw)!=fmt.size:
        raise ValueError("bad record length")
    r=fmt.unpack(raw)
    verify(r)
    return dict(goal=r[0:3],velocity=r[3:6],speed=r[6],
                **dict(zip(FLAGS,map(bool,r[7:13]))),grace=int(r[13]),pitch=r[14],
                depth=r[15:18],low=r[18],high=r[19],floor=r[20])
