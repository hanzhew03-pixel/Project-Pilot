"""Isolate high-speed wall kick saturation on four faces of the exchange."""
import csv
from itertools import product
from math import hypot,sqrt
import sys

from tools.momentum_lab import Map,MAX_SPEED,wall
from tools.roof_drill import PROFILES


BOUNDARY=sqrt(MAX_SPEED**2-175**2)


def panel():
    scene=Map()
    speeds=(179,180,240,319,320,350,BOUNDARY-.001,BOUNDARY,BOUNDARY+.001,400,430)
    for name,axis,side,sign,speed,tick in product(PROFILES,(0,1),(-1,1),(-1,1),speeds,(1,7,30,52,53,54)):
        r=wall(scene,speed,side,sign,tick,PROFILES[name],axis)
        v=r["kick_velocity"]
        outcome="kick" if v else "below_entry" if speed<180 else "left_face"
        yield dict(profile=name,axis=axis,side=side,direction=sign,speed=speed,requested=tick,
                   outcome=outcome,active=r["touch_ticks"],tangent=v[1-axis]*sign if v else None,
                   normal=v[axis]*side if v else None,vertical=v[2] if v else None,
                   horizontal=hypot(*v[:2]) if v else None)


if __name__=="__main__":
    writer=None
    for row in panel():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
