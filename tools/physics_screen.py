"""Offline screening against report 030 §6. No raw data or parameter fitting."""
import json
from tools.pilot_sim import Action, Course, HZ
from tools.urban_arena import Arena, Trial, PUBLIC

# Published height increments only. The historical reference frame needs checking.
OBSERVED = (73.8, 73.9, 73.0, 73.6)


def screen():
    floor = ((-500, -200, -40), (2000, 200, 0))
    course = Course((0, 0, 0), 2000, -500, (floor,))
    targets = tuple((str(i), (i * 400, 0, 0)) for i in range(1, 5))
    env = Arena(Trial(course, targets), physics=PUBLIC)
    run = [env.step(Action(1)) for _ in range(HZ // 2)]
    coast = [env.step(Action()) for _ in range(HZ)]
    if not coast[-1].grounded or coast[-1].speed > 1:
        raise ValueError("unstable launch")
    heights = [0.]
    for tick in range(1, 2 * HZ + 1):
        state = env.step(Action(jump=tick <= 5))
        heights.append(state.pos[2] - coast[-1].pos[2])
        if state.grounded:
            if tick == 1 or "land" not in state.events:
                raise ValueError("missing jump or landing")
            break
    else:
        raise ValueError("missing landing")
    # Any sampling phase with consecutive observations <=7 ticks apart
    # bracketing the apex must see at least the lower bound below.
    peak = heights.index(max(heights))
    bound = min(max(heights[i], heights[j])
                for i in range(peak + 1)
                for j in range(peak, min(i + 7, len(heights) - 1) + 1))
    return dict(run_peak=max(s.speed for s in run),
                stop_tick=next(i for i, s in enumerate(coast, 1) if s.speed <= 1),
                jump_ticks=tick, apex=max(heights), min_sampled_apex=bound,
                observed_range=[min(OBSERVED), max(OBSERVED)],
                gap_to_highest=bound - max(OBSERVED))


if __name__ == "__main__":
    print(json.dumps(screen(), indent=2))
