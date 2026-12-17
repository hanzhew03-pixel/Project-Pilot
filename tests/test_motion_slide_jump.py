import json
import unittest

from tools.check_motion import check_motion
from tools.slide_jump import NEEDED


def trace(*, patches=None, actions=None, pose=False, channels=NEEDED, count=10):
    # 0.2、0.4、0.6 s 触地起跳，0.8 s 最终落地。无需地面长蹲。
    if actions is None:
        actions = {i: [("land", 0), ("jump_press", 0), ("jump", 0)] for i in (2, 4, 6)}
        actions[8] = [("land", 0)]
    serial = 0
    for i in range(count):
        events = []
        for kind, delta in actions.get(i, []):
            events.append(dict(id=serial, kind=kind, time_s=round(i/10+delta, 6)))
            serial += 1
        row = dict(version=2, run_id="synthetic", session="one", source="server",
                   map="mp_angel_city", seq=i, time_s=i/10, position=[0, 0, 10],
                   velocity=[300, 0, 0], grounded=i >= 8, wall_running=False,
                   forward=int(i == 0), right=0, jump_down=None,
                   crouch_down=None if pose else True, crouched=True, sliding=None,
                   yaw_deg=None, pitch_deg=None, channels=sorted(channels), events=events)
        yield json.dumps(row | (patches or {}).get(i, {}))


def result(**kwargs):
    return check_motion(trace(**kwargs))["slide_jump_hints"]["held"]


class SlideJumpTests(unittest.TestCase):
    def test_three_links_and_unclosed_tail(self):
        report = check_motion(trace(patches={8: dict(velocity=[240, 0, 30])}))
        held = report["slide_jump_hints"]["held"]
        for field in ("timed_presses", "takeoffs", "completed", "longest",
                      "completed_after_axis_release", "longest_after_axis_release"):
            self.assertEqual(held[field], 3)
        self.assertAlmostEqual(held["mean_speed_ratio"], (1+1+.8)/3)
        self.assertEqual(report["missing"]["sliding"], 10)
        self.assertEqual(result(count=7)["completed"], 2)

    def test_release_then_crouch_later(self):
        actions = {3: [("land", 0), ("jump_press", 0), ("jump", 0)], 5: [("land", 0)]}
        held = result(actions=actions, patches={0: dict(crouch_down=False),
                                               1: dict(crouch_down=False)})
        self.assertEqual(held["completed_after_axis_release"], 1)

    def test_neutral_axis_without_seen_release(self):
        held = result(patches={0: dict(forward=0)})
        self.assertEqual(held["completed"], 3)
        self.assertEqual(held["completed_after_axis_release"], 0)
        self.assertEqual(result(patches={1: dict(forward=1)})["longest_after_axis_release"], 0)

    def test_no_assumed_key_or_missing_channels(self):
        report = check_motion(trace(pose=True))["slide_jump_hints"]
        self.assertIsNone(report["held"])
        self.assertEqual(report["pose_only"]["completed"], 3)
        self.assertIsNone(result(channels=NEEDED-{"double_jump"}))
        self.assertEqual(result(patches={3: dict(crouch_down=False)})["longest"], 1)

    def test_timing_across_rows_and_early_press(self):
        actions = {2: [("jump_press", -.005)], 3: [("land", -.095), ("jump", -.09)],
                   5: [("land", 0)]}
        self.assertEqual(result(actions=actions)["completed"], 1)
        actions[2] = [("jump_press", -.05)]
        self.assertEqual(result(actions=actions)["timed_presses"], 0)
        actions[2] = [("jump_press", 0)]
        actions[3] = [("land", -.095), ("jump", 0)]
        self.assertEqual(result(actions=actions)["takeoffs"], 0)

    def test_partial_signals_and_no_air_are_not_links(self):
        for kind in ("jump", "jump_press", "double_jump"):
            actions = {2: [("land", 0), (kind, 0)], 4: [("land", 0)]}
            self.assertEqual(result(actions=actions)["completed"], 0)
        self.assertEqual(result(patches={i: dict(grounded=True) for i in range(2, 8)})["completed"], 0)

    def test_breaks_cut_chain(self):
        for patch in (dict(time_s=.34), dict(wall_running=True), dict(forward=1),
                      dict(grounded=None), dict(crouch_down=None)):
            with self.subTest(patch=patch):
                self.assertLess(result(patches={3: patch})["longest"], 3)
        for kind in ("double_jump", "wall_start", "wall_end"):
            actions = {2: [("land", 0), ("jump_press", 0), ("jump", 0)],
                       3: [(kind, 0)], 4: [("land", 0)]}
            self.assertEqual(result(actions=actions)["completed"], 0)

    def test_horizontal_threshold(self):
        self.assertEqual(result(patches={1: dict(velocity=[260, 0, 999])})["completed"], 2)


if __name__ == "__main__":
    unittest.main()
