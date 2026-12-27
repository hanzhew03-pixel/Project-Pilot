"""Additional deterministic timings outside the original skill-chain grid."""
import csv
from itertools import product
import sys
from tools.skill_chain import MODES,run


def timings():
    # Coprime traversal of staggered kick, reset and landing delays.
    for i in range(24):
        yield 36+(i*7)%24,13+(i*13)%35,1+(i*5)%11


def matrix():
    for p,side,sign,t in product(MODES,(-1,1),(-1,1),timings()):
        for lag in (None,5,6,7):
            opts={} if lag is None else dict(drift=20,period=3,lag=lag)
            yield run(p,"city",side,sign,*t,**opts)


if __name__=="__main__":
    writer=None
    for row in matrix():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
