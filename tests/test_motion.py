import json
import unittest

from tools.check_motion import CHANNELS, check_motion, iter_motion
from tools.check_observations import parse


def frame(i, **changes):
    data = dict(version=2, run_id="synthetic-run", session="s1", source="server",
                map="mp_angel_city", seq=i, time_s=i/10, position=[0, 0, 10],
                velocity=[260, 0, 0], grounded=False, wall_running=False,
                forward=1, right=0, jump_down=None, crouch_down=None, crouched=None,
                sliding=None, yaw_deg=None, pitch_deg=None, channels=sorted(CHANNELS), events=[])
    return json.dumps(data | changes)


def event(i, kind, at):
    return dict(id=i, kind=kind, time_s=at)


class SlideHintTests(unittest.TestCase):
    @staticmethod
    def hints(*patches):
        rows = []
        for i, patch in enumerate(patches):
            fields = dict(grounded=True, velocity=[210, 180, 0], crouch_down=True)
            rows.append(frame(i, **(fields | patch)))
        return check_motion(rows)["slide_hints"]

    def test_only_continuous_fast_ground_movement(self):
        for patch in (dict(velocity=[260, 0, 999]), dict(velocity=[0, 100, 500]),
                      dict(grounded=False), dict(grounded=None), dict(wall_running=True),
                      dict(wall_running=None), dict(sliding=False),
                      dict(crouch_down=False, crouched=True)):
            with self.subTest(patch=patch):
                self.assertEqual(self.hints({}, patch, {})["held"]["runs"], 0)

    def test_minimum_duration_and_release(self):
        self.assertEqual(self.hints({}, dict(time_s=.05))["held"]["runs"], 0)
        self.assertEqual(self.hints({}, dict(time_s=.08))["held"]["runs"], 1)
        self.assertEqual(self.hints({}, {}, {}, {}, dict(crouch_down=False),
                                    {}, {}, {})["held"]["runs"], 2)

    def test_event_or_gap_breaks_continuity(self):
        self.assertEqual(self.hints({}, dict(time_s=.126))["held"]["runs"], 0)
        for name in ("jump", "double_jump", "land", "wall_start", "wall_end", "slide_end"):
            self.assertEqual(self.hints({}, dict(events=[event(0, name, .05)]))["held"]["runs"], 0)

    def test_unknown_hold_separate_from_pose(self):
        pose = dict(crouch_down=None, crouched=True)
        summary = self.hints(pose, pose, pose)
        self.assertEqual(summary["held"], dict(observed_samples=0, runs=None))
        self.assertEqual(summary["pose_only"], dict(observed_samples=3, runs=1))
        self.assertEqual(self.hints({}, pose, {})["held"]["runs"], 0)
        missing = self.hints(dict(crouch_down=None), dict(crouch_down=None))
        self.assertIsNone(missing["pose_only"]["runs"])

    def test_does_not_generate_slide_events(self):
        report = check_motion([frame(i, velocity=[270, 0, 0], grounded=True,
                                     crouch_down=True, channels=[]) for i in range(3)])
        self.assertEqual(report["slide_hints"]["held"]["runs"], 1)
        self.assertEqual(report["missing"]["sliding"], 3)
        self.assertIsNone(report["events"]["slide_start"])
        self.assertIsNone(report["events"]["slide_end"])


class MotionTests(unittest.TestCase):
    def test_same_tick_and_distinct_jump_signals(self):
        result = check_motion([
            frame(0), frame(1, events=[event(0, "jump_press", .05), event(1, "jump", .05)]),
            frame(2, events=[event(2, "double_jump", .1)]),
        ])
        for key in ("jump_press", "jump", "double_jump"):
            self.assertEqual(result["events"][key], 1)
        self.assertEqual(result["events"]["land"], 0)
        self.assertEqual(result["missing"]["jump_down"], 3)
        self.assertEqual(result["pairs"]["event"], 2)

    def test_missing_event_source_is_not_zero(self):
        report = check_motion([frame(i, channels=["jump"], crouched=True) for i in range(3)])
        self.assertIsNone(report["events"]["double_jump"])
        self.assertIsNone(report["events"]["slide_start"])
        self.assertEqual(report["missing"]["sliding"], 3)
        self.assertEqual(report["pairs"]["unknown_channels"], 2)
        self.assertEqual(report["pairs"]["candidate"], 0)

    def test_coverage_and_angle_wrap(self):
        report = check_motion([frame(0, yaw_deg=179), frame(1, yaw_deg=-179),
                               frame(2), frame(3, sliding=True), frame(4, grounded=True),
                               frame(5, time_s=.6)])
        self.assertEqual(report["candidate_yaw_pairs"], 1)
        self.assertEqual(report["mean_abs_yaw_delta_deg"], 2)
        self.assertEqual(report["pairs"], dict(gap=1, ground_wall_or_unknown=1, slide=1,
                                               event=0, unknown_channels=0, candidate=2))

    def test_reject_stale_or_mixed_frames_and_bad_fields(self):
        for change in [dict(run_id="other"), dict(session="other"), dict(seq=3),
                       dict(source="client"), dict(time_s=0), dict(map="other"),
                       dict(channels=[]), dict(channels=["land", "land"]),
                       dict(jump_pressed=True), dict(crouch_down=1), dict(version=1),
                       dict(yaw_deg=181), dict(pitch_deg=-91), dict(sliding="true"),
                       dict(velocity=[0, 0, float("nan")]), dict(forward=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_motion([frame(0), frame(1, **change)])

    def test_reject_invalid_events(self):
        for events in [[event(0, "jump", -.1)], [event(0, "jump", .11)],
                       [event(0, "land", .08), event(1, "jump", .05)],
                       [event(1, "land", .05)], [event(0, "wrong", .05)],
                       [event(False, "jump", .05)], [event(0, "land", True)]]:
            with self.subTest(events=events), self.assertRaises(ValueError):
                check_motion([frame(0), frame(1, events=events)])
        with self.assertRaises(ValueError):
            check_motion([frame(0, channels=[]),
                          frame(1, channels=[], events=[event(0, "land", .1)])])
        with self.assertRaises(ValueError):
            check_motion([frame(0, events=[event(0, "jump", 0)]), frame(1)])
        with self.assertRaises(ValueError):
            check_motion([frame(0), frame(1, events=[event(0, "land", .1)]),
                          frame(2, events=[event(0, "land", .1)])])

    def test_strict_v1_separation_and_no_raw_errors(self):
        with self.assertRaises(ValueError):
            parse(frame(0))
        for lines in ([], [frame(0)], [frame(0), '{"private":"raw"}'],
                      [frame(0), frame(1)[:-1] + ', "seq": 1}']):
            with self.assertRaises(ValueError) as caught:
                check_motion(lines)
            self.assertNotIn("raw", str(caught.exception))
        rows = list(iter_motion([frame(0), frame(1)]))
        self.assertNotIn("jump_pressed", rows[0])


if __name__ == "__main__":
    unittest.main()
