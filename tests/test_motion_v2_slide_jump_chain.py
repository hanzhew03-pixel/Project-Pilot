import json
from pathlib import Path
import unittest

from tools.check_motion import check_motion
from tools.extract_motion import RAW_PREFIX, extract_motion, summarize_motion
from tools.slide_jump import NEEDED

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "0123456789abcdef0123456789abcdef"
CHANNELS = sorted(NEEDED)


def raw_line(kind, **fields):
    return RAW_PREFIX + json.dumps({"kind": kind, **fields}, separators=(",", ":"))


def base_row(i, run_id, session, channels):
    return dict(
        version=2, run_id=run_id, session=session, source="server",
        map="mp_angel_city", seq=i, time_s=round(i / 10, 6),
        position=[0, 0, 10], velocity=[300, 0, 0], grounded=False,
        wall_running=False, forward=0, right=0, jump_down=None,
        crouch_down=True, crouched=True, sliding=None,
        yaw_deg=None, pitch_deg=None, channels=sorted(channels), events=[],
    )


def raw_capture(segments, token=TOKEN):
    batch = "m2b_" + token
    run_id = "m2r_" + token
    lines = [raw_line("batch_start", batch=batch, run_id=run_id,
                      source="server", map="mp_angel_city")]
    for seg_index, seg in enumerate(segments, 1):
        session = seg["session"]
        channels = sorted(seg.get("channels", CHANNELS))
        defaults = seg.get("defaults", {})
        lines.append(raw_line("segment_start", batch=batch, run_id=run_id,
                              session=session, segment=seg_index,
                              channels=channels))
        next_id = 0
        for i, spec in enumerate(seg["rows"]):
            spec = dict(spec)
            event_specs = spec.pop("events", [])
            events = []
            for kind, at in event_specs:
                events.append({"id": next_id, "kind": kind, "time_s": at})
                next_id += 1
            row = base_row(i, run_id, session, channels)
            row.update(defaults)
            row.update(spec)
            row["events"] = events
            lines.append(raw_line("frame", batch=batch, run_id=run_id,
                                  session=session, segment=seg_index, row=row))
        rows = seg["rows"]
        lines.append(raw_line("segment_end", batch=batch, run_id=run_id,
                              session=session, segment=seg_index,
                              count=len(rows), last_seq=len(rows) - 1,
                              reason=seg.get("reason", "stop")))
    lines.append(raw_line("batch_end", batch=batch, run_id=run_id,
                          segments=len(segments),
                          reason=segments[-1].get("reason", "stop")))
    return lines


def straight_rows(n, **defaults):
    final = 2 * n + 2
    takeoffs = set(range(2, 2 * n + 1, 2))
    specs = []
    for i in range(final + 1):
        t = round(i / 10, 6)
        spec = {"time_s": t, "grounded": i == final}
        if i in takeoffs:
            spec["events"] = [("land", t), ("jump_press", t), ("jump", t)]
        elif i == final:
            spec["events"] = [("land", t)]
        for key, value in defaults.items():
            spec.setdefault(key, value)
        specs.append(spec)
    return [dict(spec, **{}) for spec in specs]


def held_fields(**overrides):
    result = dict(
        approaches=0, approaches_after_axis_release=0, timed_presses=0,
        takeoffs=0, completed=0, longest=0,
        completed_after_axis_release=0, longest_after_axis_release=0,
        mean_speed_ratio=None,
    )
    result.update(overrides)
    return result


class SlideJumpChainTests(unittest.TestCase):
    def report(self, segments, token=TOKEN):
        batch = "m2b_" + token
        lines = raw_capture(segments, token=token)
        extracted = extract_motion(lines, batch)
        summary = summarize_motion(lines, batch)
        self.assertEqual(summary["segments"], len(segments))
        for index, rows in enumerate(extracted):
            self.assertEqual(check_motion(rows), summary["checks"][index])
            for line in rows:
                row = json.loads(line)
                self.assertNotIn("kind", row)
        return extracted, summary

    def test_straight_three_and_five_links(self):
        for n in (3, 5):
            with self.subTest(n=n):
                extracted, summary = self.report([
                    dict(session="sess-chain", rows=straight_rows(n)),
                ])
                hints = summary["checks"][0]["slide_jump_hints"]
                self.assertIsNone(hints["pose_only"])
                self.assertEqual(hints["held"], held_fields(
                    approaches=n + 1, timed_presses=n, takeoffs=n,
                    completed=n, longest=n, mean_speed_ratio=1.0,
                ))
                self.assertEqual(summary["checks"][0]["missing"]["sliding"],
                                 2 * n + 3)
                for line in extracted[0]:
                    self.assertIsNone(json.loads(line)["sliding"])

    def test_release_forward_then_crouch_later(self):
        rows = [
            dict(time_s=0.0, forward=1, crouch_down=False, crouched=False),
            dict(time_s=0.1, forward=0, crouch_down=False, crouched=False),
            dict(time_s=0.2, forward=0, crouch_down=True, crouched=True),
            dict(time_s=0.3, grounded=False,
                 events=[("land", 0.3), ("jump_press", 0.3), ("jump", 0.3)]),
            dict(time_s=0.4, grounded=False),
            dict(time_s=0.5, grounded=False,
                 events=[("land", 0.5), ("jump_press", 0.5), ("jump", 0.5)]),
            dict(time_s=0.6, grounded=False),
            dict(time_s=0.7, grounded=False,
                 events=[("land", 0.7), ("jump_press", 0.7), ("jump", 0.7)]),
            dict(time_s=0.8, grounded=False),
            dict(time_s=0.9, grounded=True, events=[("land", 0.9)]),
        ]
        _, summary = self.report([dict(session="sess-release", rows=rows)])
        held = summary["checks"][0]["slide_jump_hints"]["held"]
        self.assertEqual(held, held_fields(
            approaches=4, approaches_after_axis_release=4, timed_presses=3,
            takeoffs=3, completed=3, longest=3,
            completed_after_axis_release=3, longest_after_axis_release=3,
            mean_speed_ratio=1.0,
        ))

    def test_no_observed_axis_release_is_not_counted(self):
        _, summary = self.report([dict(session="sess-norelease",
                                       rows=straight_rows(3))])
        held = summary["checks"][0]["slide_jump_hints"]["held"]
        self.assertEqual(held["completed"], 3)
        self.assertEqual(held["longest"], 3)
        self.assertEqual(held["approaches"], 4)
        self.assertEqual(held["approaches_after_axis_release"], 0)
        self.assertEqual(held["completed_after_axis_release"], 0)
        self.assertEqual(held["longest_after_axis_release"], 0)

    def test_pose_only_separate_from_held_and_sliding_unchanged(self):
        extracted, summary = self.report([dict(
            session="sess-pose", rows=straight_rows(
                3, crouch_down=None, crouched=True),
        )])
        hints = summary["checks"][0]["slide_jump_hints"]
        self.assertIsNone(hints["held"])
        self.assertEqual(hints["pose_only"], held_fields(
            approaches=4, timed_presses=3, takeoffs=3,
            completed=3, longest=3, mean_speed_ratio=1.0,
        ))
        check = summary["checks"][0]
        self.assertEqual(check["missing"]["crouch_down"], 9)
        self.assertEqual(check["missing"]["sliding"], 9)
        for line in extracted[0]:
            self.assertIsNone(json.loads(line)["sliding"])

    def test_landing_and_press_split_across_sample_frames(self):
        rows = [
            dict(time_s=0.0, grounded=False),
            dict(time_s=0.1, grounded=False),
            dict(time_s=0.19, grounded=False),
            dict(time_s=0.20, grounded=False, events=[("land", 0.195)]),
            dict(time_s=0.21, grounded=False,
                 events=[("jump_press", 0.201), ("jump", 0.202)]),
            dict(time_s=0.30, grounded=False),
            dict(time_s=0.40, grounded=True, events=[("land", 0.400)]),
        ]
        _, summary = self.report([dict(session="sess-split", rows=rows)])
        held = summary["checks"][0]["slide_jump_hints"]["held"]
        self.assertEqual(held, held_fields(
            approaches=2, timed_presses=1, takeoffs=1, completed=1,
            longest=1, mean_speed_ratio=1.0,
        ))

    def test_double_jump_crouch_release_and_gap_breaks(self):
        takeoff = [("land", 0.2), ("jump_press", 0.2), ("jump", 0.2)]
        base = [
            dict(time_s=0.0), dict(time_s=0.1),
            dict(time_s=0.2, events=takeoff),
            dict(time_s=0.3),
            dict(time_s=0.4, grounded=True, events=[("land", 0.4)]),
        ]
        cases = {
            "double_jump": (
                base[:3] + [
                    dict(time_s=0.3, events=[("double_jump", 0.3)]),
                    base[4],
                ],
                dict(session="sess-double"),
                2,
            ),
            "crouch_release": (
                base[:3] + [
                    dict(time_s=0.3, crouch_down=False, crouched=False),
                    dict(time_s=0.4, grounded=True, crouch_down=False,
                         crouched=False, events=[("land", 0.4)]),
                ],
                dict(session="sess-crouch"),
                1,
            ),
            "gap": (
                base[:3] + [
                    dict(time_s=0.35),
                    dict(time_s=0.45, grounded=True, events=[("land", 0.45)]),
                ],
                dict(session="sess-gap"),
                2,
            ),
        }
        for name, (rows, meta, approaches) in cases.items():
            with self.subTest(name=name):
                _, summary = self.report([meta | dict(rows=rows)])
                held = summary["checks"][0]["slide_jump_hints"]["held"]
                self.assertEqual(held, held_fields(
                    approaches=approaches, timed_presses=1, takeoffs=1,
                    completed=0, longest=0, mean_speed_ratio=None,
                ))

    def test_segment_boundary_breaks_chain_and_summary_is_redacted(self):
        seg1_rows = [
            dict(time_s=0.0), dict(time_s=0.1),
            dict(time_s=0.2, events=[
                ("land", 0.2), ("jump_press", 0.2), ("jump", 0.2)]),
        ]
        seg2_rows = [
            dict(time_s=0.2),
            dict(time_s=0.3, events=[("land", 0.3)]),
        ]
        extracted, summary = self.report([
            dict(session="SESSION_SECRET_MARKER", rows=seg1_rows,
                 reason="rollover"),
            dict(session="SESSION_SECRET_MARKER_2", rows=seg2_rows,
                 reason="stop"),
        ])
        first = summary["checks"][0]["slide_jump_hints"]["held"]
        second = summary["checks"][1]["slide_jump_hints"]["held"]
        self.assertEqual(first, held_fields(
            approaches=1, timed_presses=1, takeoffs=1,
            completed=0, longest=0, mean_speed_ratio=None,
        ))
        self.assertEqual(second, held_fields(
            approaches=1, timed_presses=0, takeoffs=0,
            completed=0, longest=0, mean_speed_ratio=None,
        ))
        dumped = json.dumps(summary)
        for marker in ("SESSION_SECRET_MARKER", "SESSION_SECRET_MARKER_2",
                       "m2b_" + TOKEN, "m2r_" + TOKEN):
            self.assertNotIn(marker, dumped)
        self.assertEqual(len(extracted), 2)
        for segment in extracted:
            for line in segment:
                self.assertIsNone(json.loads(line)["sliding"])

    def test_sliding_values_preserved_and_summary_redacted(self):
        rows = [
            dict(time_s=0.0, sliding=None),
            dict(time_s=0.1, sliding=False),
            dict(time_s=0.2, sliding=True),
        ]
        lines = raw_capture([dict(session="SESSION_SECRET_MARKER", rows=rows)])
        batch = "m2b_" + TOKEN
        extracted = extract_motion(lines, batch)
        values = [json.loads(line)["sliding"] for line in extracted[0]]
        self.assertEqual(values, [None, False, True])
        summary = summarize_motion(lines, batch)
        dumped = json.dumps(summary)
        self.assertNotIn("SESSION_SECRET_MARKER", dumped)
        self.assertNotIn("m2b_" + TOKEN, dumped)
        self.assertEqual(summary["checks"][0]["missing"]["sliding"], 1)

    def test_draft_finalize_stop_at_rechecks_current_player_and_map_statically(self):
        text = (ROOT / "northstar" / "drafts" / "motion_v2_0.1.0" /
                "pp_motion_v2.gnut.txt").read_text(encoding="utf-8")
        helper = text.split("bool function PP_MV2_PlayerIsCurrent( entity player )",
                            1)[1].split("\n}", 1)[0]
        for token in ("player == null", "IsValid( player )", "IsAlive( player )",
                      'GetMapName() != "mp_angel_city"', "GetPlayerArray()",
                      "players.len() == 1", "players[0] == player"):
            self.assertIn(token, helper)
        finalizer = text.split("void function PP_MV2_FinalizeStopAt( float stopAt )",
                               1)[1].split("\n}", 1)[0]
        check_pos = finalizer.index("PP_MV2_PlayerIsCurrent( file.hookPlayer )")
        emit_pos = finalizer.index("PP_MV2_EmitFrame( stopAt )")
        self.assertLess(check_pos, emit_pos)
        self.assertIn('reason = "event_loss"', finalizer)
        self.assertIn("file.pendingKinds.len() > 0", finalizer)


if __name__ == "__main__":
    unittest.main()
