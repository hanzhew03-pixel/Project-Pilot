"""Replay suspect contacts until departure or termination; never infer intent."""
import argparse
import csv
import json
from pathlib import Path
import sys

from tools.support_report import describe,summarize
from tools.support_window import Arena,plan,scene,evaluate,coverage


class Follow(Arena):
    def __init__(self,base,records):
        self.records=records
        self.current=None
        self.waiting=None
        super().__init__(base.trial,physics=base.physics,spatial=base.spatial)

    def step(self,action):
        before=self.state
        state=super().step(action)
        if "land" in state.events:
            if self.waiting is not None:
                row=self.waiting
                row["return_tick"]=state.tick
                row["height_change"]=state.pos[2]-row["z"]
                self.waiting=None
            if state.tick in self.records:
                self.current=self.records[state.tick]
                self.current.update(z=state.pos[2],gates_before=len(before.entries),
                                    gate_gains=0,last_ground=state.tick,departure=None,
                                    cause=None,first_full=None,return_tick=None,height_change=None)
        row=self.current
        if row is not None:
            if state.grounded:
                row["gate_gains"]+=len(state.entries)-len(before.entries)
                row["last_ground"]=state.tick
                if row["first_full"] is None and coverage(state.pos,self.course.boxes)>=1-1e-6:
                    row["first_full"]=state.tick-row["tick"]
                if state.end:
                    row["cause"]="end"
                    self.current=None
            else:
                row["departure"]=state.tick
                row["cause"]="jump" if "jump" in state.events else "edge"
                self.waiting=row
                self.current=None
        return state


def review(record):
    summarize(record)
    i,mode=record["index"],record["mode"]
    case=plan()[i]
    if i<0 or tuple(record["case"])!=case:
        raise ValueError("mismatched case")
    rows={}
    for hit in record["contacts"]:
        d=describe(hit,record["result"]["ticks"])
        if d["minimum"]<.5 or d["outcome"]=="edge":
            rows[hit["tick"]]=dict(index=i,mode=mode,tick=hit["tick"],initial=d["initial"],
                                    minimum=d["minimum"],window=d["outcome"])
    if rows:
        result=evaluate(scene(),case,i,mode,observer=lambda base:Follow(base,rows))
        if result!=record["result"] or any(not row.get("cause") for row in rows.values()):
            raise RuntimeError("contact replay mismatch")
    return list(rows.values())


def audit(stream):
    seen=set()
    for line in stream:
        record=json.loads(line)
        key=record["index"],record["mode"]
        if key in seen:
            raise ValueError("duplicate trial")
        seen.add(key)
        yield from review(record)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    args=parser.parse_args()
    with args.input.open(encoding="utf-8-sig") as f:
        writer=None
        for row in audit(f):
            if writer is None:
                writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
