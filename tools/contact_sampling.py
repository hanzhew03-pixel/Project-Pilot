"""Sampling loss in synthetic wall encounters. No live input or inferred real frames."""
from statistics import mean
import json
from tools.wall_approach import approach,Map


def analyze(run,intervals):
    """All integer sampling offsets over one period of an interval pattern."""
    if (type(intervals) is not tuple or not 1<=len(intervals)<=16 or
            any(type(t) is not int or not 1<=t<=60 for t in intervals)):
        raise ValueError("expected positive integer intervals")
    trace=run["trace"]
    period=sum(intervals)
    offsets=[sum(intervals[:i]) for i in range(len(intervals))]
    phase_rows=[]
    for phase in range(period):
        samples=[i for i in range(len(trace)) if (i-phase)%period in offsets]
        first=next((i for i in samples if trace[i][1]),None)
        contact=run["contact_tick"]
        row=dict(phase=phase,contact_sample=contact in samples,first_wall=first,
                 delay=None,bias=None,raw_change=None)
        if first is not None:
            row["delay"]=first-run["start_tick"]
            row["bias"]=trace[first][0]-run["contact_speed"]
            before=[i for i in samples if i<first]
            if before:
                row["raw_change"]=trace[first][0]-trace[before[-1]][0]
        phase_rows.append(row)
    return phase_rows


def summary(run,intervals):
    rows=analyze(run,intervals)
    visible=[r for r in rows if r["first_wall"] is not None]
    changes=[r["raw_change"] for r in visible if r["raw_change"] is not None]
    return dict(angle=run["angle"],intervals=intervals,phases=len(rows),
                contact_samples=sum(r["contact_sample"] for r in rows),
                wall_samples=len(visible),paired=len(changes),
                apparent_gain=sum(v>0 for v in changes),
                apparent_loss=sum(v<0 for v in changes),
                mean_first_bias=mean(r["bias"] for r in visible) if visible else None,
                max_detection_delay=max((r["delay"] for r in visible),default=None))


if __name__=="__main__":
    scene=Map()
    for angle in (15,30,45,47):
        run=approach(scene,angle,gap=28,record=True)
        for pattern in ((1,),(6,),(7,),(6,7)):
            print(json.dumps(summary(run,pattern)))
