"""Paired sweeps over constant observation offsets. Never perturb ground truth."""
import csv
from itertools import product
import sys
from tools.alley_link import link
from tools.roof_drill import PROFILES


def matrix():
    for args in product(PROFILES,(52,60,65),(0,1,3,6,12),(0,3),("long",),(6,12)):
        for dy,dv in product((0,-4,4),(0,-8,8)):
            row=link(*args,bias_y=dy,bias_v=dv)
            yield dict(row,bias_y=dy,bias_v=dv,buffered=row["passed"] and row["gap"]>=8)


if __name__=="__main__":
    writer=None
    for row in matrix():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
