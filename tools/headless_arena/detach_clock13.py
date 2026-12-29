"""Clock for a jump edge following a natural wall timeout. Times in seconds."""
import math

def classify(age,edge,offset,window,available):
    for x in (age,window,0 if offset is None else offset):
        if type(x) not in (int,float) or not math.isfinite(x):
            raise ValueError('time')
    if type(edge) is not bool or type(available) is not bool or age<0 or window<=0:
        raise ValueError('clock')
    if not edge:return None
    if age+(offset or 0)<window-1e-12:return 'kick'
    return 'double' if available else None
