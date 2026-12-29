import math


def world_axis(yaw,f,r):
    if not all(math.isfinite(x) for x in (yaw,f,r)):raise ValueError('nonfinite')
    norm=math.hypot(f,r)
    if not norm:return 0.,0.
    a=math.radians(yaw)
    c,s=math.cos(a),math.sin(a)
    return (c*f+s*r)/norm,(s*f-c*r)/norm


def spans(n,starts):
    if (type(n) is not int or n<=0 or not isinstance(starts,list) or not starts or starts[0]!=0
        or any(type(x) is not int or not 0<=x<n for x in starts)
        or any(b<=a for a,b in zip(starts,starts[1:]))):
        raise ValueError('invalid trial sequence')
    return list(zip(starts,starts[1:]+[n]))
