"""Independent box-face contact coverage for offline replay diagnostics."""
from math import isfinite

from tools.pilot_sim import RADIUS,STANDING,CROUCHED


# Adapted from the reviewed rectangle union in MiMo draft 118.
def union_area(rectangles) -> float:
    '''Return the exact union area of ordered, axis-aligned rectangles.'''
    clean: list[tuple[float, float, float, float]] = []
    for rectangle in rectangles:
        if not isinstance(rectangle, (list, tuple)) or len(rectangle) != 4:
            raise ValueError('each rectangle must contain x0, x1, y0, y1')
        if not all(type(item) in (int,float) and isfinite(item) for item in rectangle):
            raise ValueError('rectangle coordinates must be finite')
        x0, x1, y0, y1 = (float(item) for item in rectangle)
        if x1 < x0 or y1 < y0:
            raise ValueError('rectangle bounds must be ordered')
        if x1 > x0 and y1 > y0:
            clean.append((x0, x1, y0, y1))
    if not clean:
        return 0.0

    xs = sorted({r[0] for r in clean} | {r[1] for r in clean})
    ys = sorted({r[2] for r in clean} | {r[3] for r in clean})
    area = 0.0
    for xi in range(len(xs) - 1):
        dx = xs[xi + 1] - xs[xi]
        if dx <= 0.0:
            continue
        cx = (xs[xi] + xs[xi + 1]) * 0.5
        for yi in range(len(ys) - 1):
            dy = ys[yi + 1] - ys[yi]
            if dy <= 0.0:
                continue
            cy = (ys[yi] + ys[yi + 1]) * 0.5
            if any(r[0] <= cx <= r[1] and r[2] <= cy <= r[3] for r in clean):
                area += dx * dy
    return area


def area(pos,boxes,face=None,crouched=False):
    """Fraction of the foot or body's contact rectangle actually on one plane."""
    if face is None:
        axis,sign,plane=2,1,pos[2]
        i,j=0,1
        start,end=pos[j]-RADIUS,pos[j]+RADIUS
    else:
        axis,sign,plane=face
        if axis not in (0,1) or sign not in (-1,1):
            raise ValueError("invalid face")
        if plane!=pos[axis]:
            return 0.
        i,j=1-axis,2
        start=pos[2]
        end=start+(CROUCHED if crouched else STANDING)
    low,high=pos[i]-RADIUS,pos[i]+RADIUS
    offset=0 if axis==2 else sign*RADIUS
    rects=[]
    for a,b in boxes:
        if (b if sign>0 else a)[axis]+offset!=plane:
            continue
        l,r=max(low,a[i]),min(high,b[i])
        t,u=max(start,a[j]),min(end,b[j])
        if l<r and t<u:
            rects.append((l,r,t,u))
    return min(1.,union_area(rects)/((high-low)*(end-start)))
