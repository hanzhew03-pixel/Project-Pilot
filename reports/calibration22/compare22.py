"""Development-only replay. Do not open formal sessions."""
import sys
from pathlib import Path


from dataclasses import replace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'calibration21'))
from endpoint21 import l, crossing, score


def refine(a,b):
    x,y=crossing(a),crossing(b)
    if x is None or y is None:
        return a,b,False
    def retime(trace,t):
        i=next(i for i,s in enumerate(trace) if s.grounded)
        return trace[:i]+[replace(trace[i],t=t)]+trace[i+1:]
    return retime(a,x),retime(b,y),True


def replay(arena,trial,skill):
    a,b=l.slice_and_replay_maneuver(arena,skill,trial['frames'],trial['events'])
    value=score(skill,a,b)
    if skill=='freefall':
        a,b,valid=refine(a,b)
        return [value,score(skill,a,b),valid]
    if skill=='wall_run':
        return [value,b[-1].pos[2]-a[-1].pos[2],b[-1].vel[2]-a[-1].vel[2]]
    return [value]
