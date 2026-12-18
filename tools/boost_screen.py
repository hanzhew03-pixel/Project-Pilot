"""PUBLIC mechanics only. Report realized velocities, never infer game inputs."""
from dataclasses import replace
import json

from tools.physics_screen import screen
from tools.pilot_sim import Action, HZ
from tools.urban_arena import Arena, WALL, PUBLIC


def transition(before, after):
    return dict(before=before.speed, after=after.speed, delta=after.speed-before.speed,
                velocity=after.vel, events=after.events)


def slide(speed):
    env = Arena(WALL, physics=PUBLIC)
    env.state = replace(env.state, pos=(100., 380., 0.), vel=(speed, 0., 0.))
    start = env.state
    first = env.step(Action(1, crouch=True))
    second = env.step(Action(1, crouch=True))
    return [transition(start, first), transition(first, second)]


def wall():
    env = Arena(WALL, physics=PUBLIC)
    for _ in range(32):
        env.step(Action(1))
    launch = env.step(Action(1, jump=True))
    states = [launch]
    for _ in range(55):
        states.append(env.step(Action(1)))
    # Same pre-step state, change only the jump key. Tick 55 tests expiry.
    exits = {}
    for tick in (2, 10, 12, 32, 53, 54, 55):
        prev = states[tick-1]
        branch = Arena(WALL, physics=PUBLIC)
        branch.state = prev
        jump = branch.step(Action(1, jump=True))
        exits[tick] = dict(vz_before=prev.vel[2], jump=transition(prev, jump),
                           hold=transition(prev, states[tick]))
    return dict(entry=transition(launch, states[1]),
                next_step=transition(states[1], states[2]),
                wall_g=(states[1].vel[2]-states[2].vel[2])*HZ,
                exits=exits)


def probe():
    env = Arena(WALL, physics=PUBLIC)
    a = env.step(Action(jump=True))
    b = env.step(Action())
    return dict(flat=screen(), free_g=(a.vel[2]-b.vel[2])*HZ,
                slides={s: slide(s) for s in (260, 265, 266, 300)},
                wall=wall())


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
