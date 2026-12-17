import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.check_motion import CHANNELS, check_motion
from tools.extract_motion import (
    RAW_PREFIX,
    extract_motion,
    main as extract_main,
    summarize_motion,
)

ROOT = Path(__file__).resolve().parents[1]
DRAFT_DIR = ROOT / "northstar" / "drafts" / "motion_v2_0.1.0"


def event(i, kind, at):
    return {"id": i, "kind": kind, "time_s": at}


def base_row(i, **changes):
    row = dict(
        version=2, run_id="run-1", session="sess-1", source="server",
        map="mp_angel_city", seq=i, time_s=i / 10, position=[0, 0, 10],
        velocity=[260, 0, 0], grounded=False, wall_running=False,
        forward=1, right=0, yaw_deg=0, pitch_deg=0, jump_down=False,
        crouch_down=None, crouched=False, sliding=None,
        channels=sorted(CHANNELS), events=[],
    )
    return {**row, **changes}


def raw_line(kind, **fields):
    return RAW_PREFIX + json.dumps({"kind": kind, **fields}, separators=(",", ":"))


def raw_segment_rows(session, channels, rows):
    result = []
    for i, row in enumerate(rows):
        result.append(base_row(i, session=session, channels=channels, **row))
    return result


def make_raw(segments, batch="bat-1", run_id="run-1", batch_reason="stop"):
    lines = [raw_line("batch_start", batch=batch, run_id=run_id,
                      source="server", map="mp_angel_city")]
    for seg in segments:
        session = seg["session"]
        channels = seg["channels"]
        segment = seg.get("segment", 1)
        rows = raw_segment_rows(session, channels, seg["rows"])
        for row in rows:
            row["run_id"] = run_id
        lines.append(raw_line(
            "segment_start", batch=batch, run_id=run_id, session=session,
            segment=segment, channels=channels,
        ))
        for row in rows:
            lines.append(raw_line(
                "frame", batch=batch, run_id=run_id, session=session,
                segment=segment, row=row,
            ))
        if seg.get("include_end", True):
            lines.append(raw_line(
                "segment_end", batch=batch, run_id=run_id, session=session,
                segment=segment, count=seg.get("count", len(rows)),
                last_seq=seg.get("last_seq", len(rows) - 1),
                reason=seg.get("reason", "stop"),
            ))
    if segments and segments[-1].get("include_batch_end", True):
        lines.append(raw_line(
            "batch_end", batch=batch, run_id=run_id,
            segments=sum(1 for s in segments if s.get("include_end", True)),
            reason=batch_reason,
        ))
    return lines


ONE_SEGMENT = [dict(session="sess-1", segment=1, channels=["jump"],
                    rows=[dict(time_s=0.0), dict(time_s=0.1)])]


class MotionExtractTests(unittest.TestCase):
    def test_same_tick_multiple_events_and_validator_reuse(self):
        channels = sorted(
            {"jump_press", "jump", "double_jump", "land", "wall_start", "wall_end"})
        rows = [
            dict(time_s=0.0),
            dict(time_s=0.1, events=[
                event(0, "jump_press", 0.05),
                event(1, "jump", 0.05),
                event(2, "double_jump", 0.05),
                event(3, "land", 0.1),
            ]),
        ]
        raw = make_raw([dict(session="sess-1", channels=channels, rows=rows)])
        segments = extract_motion(raw, "bat-1")
        self.assertEqual(len(segments), 1)
        self.assertEqual(len(segments[0]), 2)
        report = summarize_motion(raw, "bat-1")
        self.assertEqual(report["segments"], 1)
        summary = report["checks"][0]
        self.assertEqual(summary, check_motion(segments[0]))
        self.assertEqual(summary["events"]["jump_press"], 1)
        self.assertEqual(summary["events"]["jump"], 1)
        self.assertEqual(summary["events"]["double_jump"], 1)
        self.assertEqual(summary["events"]["land"], 1)
        self.assertEqual(summary["events"]["wall_start"], 0)
        self.assertEqual(summary["pairs"]["event"], 1)
        for line in segments[0]:
            self.assertNotIn("kind", json.loads(line))
            self.assertEqual(json.loads(line)["version"], 2)
        self.assertEqual(json.loads(segments[0][0])["events"], [])

    def test_unknown_channel_rejected_and_undeclared_is_null(self):
        raw = make_raw([dict(session="sess-1", channels=["jump", "unknown_chan"],
                              rows=[dict(time_s=0.0), dict(time_s=0.1)])])
        with self.assertRaises(ValueError) as caught:
            extract_motion(raw, "bat-1")
        self.assertIn("不支持的通道", str(caught.exception))
        self.assertNotIn("unknown_chan", str(caught.exception))

        report = summarize_motion(make_raw(ONE_SEGMENT), "bat-1")
        summary = report["checks"][0]
        self.assertEqual(summary["events"]["jump"], 0)
        for key in ("jump_press", "double_jump", "land", "wall_start",
                    "wall_end", "slide_start", "slide_end"):
            self.assertIsNone(summary["events"][key])
        self.assertEqual(summary["pairs"]["unknown_channels"], 1)
        self.assertEqual(summary["pairs"]["candidate"], 0)

    def test_cross_segment_events_and_ids_do_not_bleed(self):
        raw = make_raw([
            dict(session="sess-1", segment=1, channels=["jump", "double_jump"], reason="rollover",
                 rows=[dict(time_s=0.0),
                       dict(time_s=0.1, events=[event(0, "jump", 0.05)])]),
            dict(session="sess-2", segment=2, channels=["wall_start", "wall_end"],
                 rows=[dict(time_s=0.1),
                       dict(time_s=0.2, events=[event(0, "wall_start", 0.15)])]),
        ])
        segments = extract_motion(raw, "bat-1")
        self.assertEqual(len(segments), 2)
        self.assertEqual(json.loads(segments[0][0])["events"], [])
        self.assertEqual(json.loads(segments[1][0])["events"], [])
        self.assertEqual(json.loads(segments[1][1])["events"][0]["id"], 0)
        report = summarize_motion(raw, "bat-1")
        self.assertEqual(report["segments"], 2)
        first, second = report["checks"]
        self.assertEqual(first["events"]["jump"], 1)
        self.assertEqual(first["events"]["double_jump"], 0)
        self.assertIsNone(first["events"]["wall_start"])
        self.assertIsNone(first["events"]["slide_start"])
        self.assertEqual(second["events"]["wall_start"], 1)
        self.assertEqual(second["events"]["wall_end"], 0)
        self.assertIsNone(second["events"]["jump"])
        self.assertIsNone(second["events"]["double_jump"])
        dumped = json.dumps(report)
        for hidden in ("bat-1", "run-1", "sess-1", "sess-2"):
            self.assertNotIn(hidden, dumped)

    def test_prefixed_lines_and_truncated_marker(self):
        raw = ["server log"] + ["[time] " + line for line in make_raw(ONE_SEGMENT)]
        self.assertEqual(summarize_motion(raw, "bat-1")["segments"], 1)
        for partial in ("PP_MOTION_V2", "[time] PP_MOTION_V2\t{}"):
            with self.assertRaises(ValueError):
                extract_motion(raw + [partial], "bat-1")

    def test_envelope_types_and_malformed_channels(self):
        raw = make_raw(ONE_SEGMENT)
        for index, patch in (
            (2, {"segment": True}), (2, {"segment": 1.0}), (-2, {"segment": True}),
            (-2, {"reason": []}), (-1, {"reason": {}}),
            (2, {"row": base_row(0, channels=[{}])}),
        ):
            bad = raw.copy()
            obj = json.loads(bad[index][len(RAW_PREFIX):])
            bad[index] = RAW_PREFIX + json.dumps(obj | patch)
            with self.subTest(index=index, patch=patch), self.assertRaises(ValueError):
                extract_motion(bad, "bat-1")

    def test_end_must_match_last_segment(self):
        for reason in ("rollover", "respawn", "timeout"):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                extract_motion(make_raw([ONE_SEGMENT[0] | dict(reason=reason)]), "bat-1")
        for reason in ("stop", "timeout", "respawn", "map_changed", "player_changed"):
            raw = make_raw([ONE_SEGMENT[0] | dict(reason=reason)], batch_reason=reason)
            self.assertEqual(len(extract_motion(raw, "bat-1")), 1)

    def test_rollover_requires_fresh_session_and_same_boundary(self):
        first = ONE_SEGMENT[0] | dict(reason="rollover")
        second = dict(session="sess-2", segment=2, channels=["jump"],
                      rows=[dict(time_s=.1), dict(time_s=.2)])
        for left, right in (
            (ONE_SEGMENT[0], second),
            (first, second | dict(session="sess-1")),
            (first, second | dict(rows=[dict(time_s=0), dict(time_s=.1)])),
            (first, second | dict(rows=[dict(time_s=.2), dict(time_s=.3)])),
        ):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                extract_motion(make_raw([left, right]), "bat-1")

    def test_batch_start_end_and_truncation_rejected(self):
        base = make_raw(ONE_SEGMENT)
        with self.assertRaisesRegex(ValueError, "批次缺少结束标记"):
            extract_motion(base[:-1], "bat-1")
        with self.assertRaisesRegex(ValueError, "数据段尚未结束"):
            extract_motion([line for line in base
                            if '"kind":"segment_end"' not in line], "bat-1")
        with self.assertRaisesRegex(ValueError, "缺少批次起始标记"):
            extract_motion(base[1:], "bat-1")
        with self.assertRaisesRegex(ValueError, "批次起始标记重复"):
            extract_motion([base[0], base[0], *base[1:]], "bat-1")
        with self.assertRaisesRegex(ValueError, "批次结束后仍有记录"):
            extract_motion(base + [base[-1]], "bat-1")
        with self.assertRaisesRegex(ValueError, "原始记录格式无效"):
            extract_motion(base[:-1] + [base[-1][:-4]], "bat-1")
        with self.assertRaisesRegex(ValueError, "批次不匹配"):
            extract_motion(base, "other-batch")
        with self.assertRaisesRegex(ValueError, "批次数段计数不一致"):
            bad = base[:-1] + [raw_line(
                "batch_end", batch="bat-1", run_id="run-1", segments=2,
                reason="stop")]
            extract_motion(bad, "bat-1")

    def test_gap_count_mixed_segment_and_mixed_run_rejected(self):
        rows = [dict(time_s=0.0), dict(time_s=0.1), dict(time_s=0.2)]
        raw = make_raw([dict(session="sess-1", channels=["jump"], rows=rows)])
        frame_lines = [line for line in raw if '"kind":"frame"' in line]
        self.assertEqual(len(frame_lines), 3)

        # Drop the seq 1 frame and adjust the end record so only the seq gap remains.
        gap_raw = [line for line in raw if not (
            '"kind":"frame"' in line and '"seq":1' in line)]
        gap_raw = [
            line.replace('"count":3,"last_seq":2', '"count":2,"last_seq":2')
            if '"kind":"segment_end"' in line else line
            for line in gap_raw
        ]
        with self.assertRaisesRegex(ValueError, "序号缺失、重复或乱序"):
            extract_motion(gap_raw, "bat-1")

        count_bad = make_raw([dict(session="sess-1", channels=["jump"],
                                   rows=rows, count=2, last_seq=2)])
        with self.assertRaisesRegex(ValueError, "段计数或末序号不一致"):
            extract_motion(count_bad, "bat-1")
        last_bad = make_raw([dict(session="sess-1", channels=["jump"],
                                  rows=rows, count=3, last_seq=1)])
        with self.assertRaisesRegex(ValueError, "段计数或末序号不一致"):
            extract_motion(last_bad, "bat-1")

        mixed = [json.loads(line[len(RAW_PREFIX):]) if line.startswith(RAW_PREFIX)
                 else None for line in raw]
        frame_index = next(i for i, item in enumerate(mixed)
                           if item and item["kind"] == "frame"
                           and item["row"]["seq"] == 1)
        mixed[frame_index]["session"] = "sess-other"
        mixed_lines = [
            RAW_PREFIX + json.dumps(item, separators=(",", ":"))
            for item in mixed if item is not None
        ]
        with self.assertRaisesRegex(ValueError, "混入其他运行、端或段"):
            extract_motion(mixed_lines, "bat-1")

        mixed_run = [json.loads(line[len(RAW_PREFIX):]) if line.startswith(RAW_PREFIX)
                     else None for line in raw]
        mixed_run[1]["run_id"] = "run-other"
        with self.assertRaisesRegex(ValueError, "混入其他运行或段"):
            extract_motion([
                RAW_PREFIX + json.dumps(item, separators=(",", ":"))
                for item in mixed_run if item is not None
            ], "bat-1")

        segment_bad = make_raw([dict(session="sess-1", segment=2,
                                     channels=["jump"], rows=rows)])
        with self.assertRaisesRegex(ValueError, "分段标识不连续"):
            extract_motion(segment_bad, "bat-1")

        open_then_start = raw[:-1]
        # Remove segment_end so another segment_start would overlap.
        no_end = [line for line in open_then_start
                  if '"kind":"segment_end"' not in line]
        extra_start = raw_line(
            "segment_start", batch="bat-1", run_id="run-1", session="sess-2",
            segment=2, channels=["jump"])
        with self.assertRaisesRegex(ValueError, "前一段尚未结束"):
            extract_motion(no_end + [extra_start, raw[-1]], "bat-1")

    def test_bad_reasons_and_invalid_row_rejected_without_echo(self):
        raw = make_raw(ONE_SEGMENT)
        overflow = [line.replace('"reason":"stop"', '"reason":"event_overflow"')
                    if '"kind":"segment_end"' in line else line for line in raw]
        with self.assertRaisesRegex(ValueError, "数据段因丢失或溢出未完整"):
            extract_motion(overflow, "bat-1")
        batch_overflow = [line.replace('"reason":"stop"', '"reason":"event_overflow"')
                          if '"kind":"batch_end"' in line else line for line in raw]
        with self.assertRaisesRegex(ValueError, "批次因丢失或溢出未完整"):
            extract_motion(batch_overflow, "bat-1")

        # Event for an undeclared channel must fail via reused validator.
        undeclared = make_raw([dict(session="sess-1", channels=["jump"],
                                    rows=[dict(time_s=0.0),
                                          dict(time_s=0.1, events=[
                                              event(0, "land", 0.05)])])])
        with self.assertRaisesRegex(ValueError, "动作字段、批次或时序无效"):
            extract_motion(undeclared, "bat-1")

        # A row with a private extra field must not echo its content.
        bad_row = make_raw(ONE_SEGMENT)
        row_obj = json.loads(bad_row[2][len(RAW_PREFIX):])
        row_obj["row"]["private_marker"] = "RAW_SECRET_MARKER"
        bad_row[2] = RAW_PREFIX + json.dumps(row_obj, separators=(",", ":"))
        with self.assertRaises(ValueError) as caught:
            extract_motion(bad_row, "bat-1")
        self.assertNotIn("RAW_SECRET_MARKER", str(caught.exception))
        self.assertNotIn("bat-1", str(caught.exception))
        self.assertNotIn("sess-1", str(caught.exception))

    def test_desensitized_errors_and_cli_bom_crlf(self):
        secret = "RAW_SECRET_MARKER"
        malformed = RAW_PREFIX + '{"kind":"frame","secret":"' + secret + '"'
        with self.assertRaises(ValueError) as caught:
            extract_motion([malformed], secret)
        self.assertNotIn(secret, str(caught.exception))

        raw = make_raw([dict(session=secret, segment=1, channels=["jump"],
                             rows=[dict(time_s=0.0), dict(time_s=0.1)])],
                       batch=secret, run_id=secret)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "raw.txt"
            path.write_bytes(("\ufeff" + "\r\n".join(raw) + "\r\n").encode("utf-8"))
            output = io.StringIO()
            with patch("sys.argv", ["extract_motion.py", str(path), secret]), \
                    contextlib.redirect_stdout(output):
                code = extract_main()
            self.assertEqual(code, 0)
            text = output.getvalue()
            parsed = json.loads(text)
            self.assertEqual(parsed["segments"], 1)
            self.assertNotIn(secret, text)
            self.assertNotIn("sess", text)

            bad = Path(folder) / "bad.txt"
            bad.write_text(RAW_PREFIX + '{"kind":"frame","secret":"' + secret + '"',
                           encoding="utf-8")
            err = io.StringIO()
            with patch("sys.argv", ["extract_motion.py", str(bad), secret]), \
                    contextlib.redirect_stderr(err):
                self.assertEqual(extract_main(), 1)
            self.assertNotIn(secret, err.getvalue())
            self.assertNotIn(str(bad), err.getvalue())

            with patch("sys.argv", ["extract_motion.py", str(path)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(extract_main(), 2)
            with patch("sys.argv", ["extract_motion.py", folder, secret]), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(extract_main(), 2)

    def test_draft_static_contract_and_read_only_text_only(self):
        mod_path = DRAFT_DIR / "mod.json.txt"
        script_path = DRAFT_DIR / "pp_motion_v2.gnut.txt"
        self.assertTrue(mod_path.is_file())
        self.assertTrue(script_path.is_file())
        self.assertEqual(mod_path.suffix, ".txt")
        self.assertEqual(script_path.suffix, ".txt")
        self.assertNotIn("northstar\\mods", str(script_path).lower())

        mod = json.loads(mod_path.read_text(encoding="utf-8"))
        self.assertEqual(mod["Name"], "ProjectPilot.MotionV2Draft")
        commands = {item["Name"]: item["Function"] for item in mod["ConCommands"]}
        self.assertEqual(commands, {
            "pp_motion_v2_start": "PP_MV2_StartCommand",
            "pp_motion_v2_stop": "PP_MV2_StopCommand",
        })
        self.assertEqual(mod["Scripts"][0]["RunOn"], "SERVER && MP")
        self.assertEqual(mod["Scripts"][0]["Path"], "pp_motion_v2.gnut")
        self.assertEqual(mod["Scripts"][0]["ServerCallback"]["After"],
                         "PP_MV2_Init")

        text = script_path.read_text(encoding="utf-8")
        for token in (
            '"PP_MOTION_V2"', "AddPlayerMovementEventCallback",
            "RemovePlayerMovementEventCallback",
            "RemoveButtonPressedPlayerInputCallback",
            "ePlayerMovementEvents.JUMP", "ePlayerMovementEvents.DOUBLE_JUMP",
            "ePlayerMovementEvents.TOUCH_GROUND",
            "ePlayerMovementEvents.BEGIN_WALLRUN",
            "ePlayerMovementEvents.END_WALLRUN",
            "AddButtonPressedPlayerInputCallback", "IN_JUMP",
            "player.IsCrouched()",
            "player.IsInputCommandHeld( IN_JUMP )",
            "player.IsWallRunning()", "player.IsOnGround()",
            "\\\"yaw_deg\\\":null", "\\\"pitch_deg\\\":null",
            "\\\"crouch_down\\\":null", "\\\"sliding\\\":null",
            "__PP_MV2_BATCH_TOKEN_PLACEHOLDER__", "PP_MV2_TokenIsValid",
            "PP_MV2_DetachCallbacks", "PP_MV2_EventAllowed", "IsAlive",
        ):
            self.assertIn(token, text)
        self.assertNotIn("PP_LIVE_V1", text)
        self.assertNotIn("EyeAngles", text)
        self.assertNotIn("while ( yaw", text)
        self.assertNotIn("file.generation", text)
        self.assertNotIn("startCount", text)
        self.assertNotIn("IsSliding", text)
        self.assertNotIn("ePlayerMovementEvents.SLIDE", text)
        self.assertNotIn("slide_start", text)
        self.assertNotIn("slide_end", text)
        for forbidden in ("SetVelocity(", "SetOrigin(", "SetAngles(",
                          "SetEyeAngles(", "TakeWeapon", "GiveWeapon"):
            self.assertNotIn(forbidden, text)

        # Init registers no sampling path, and respawn does not auto-start.
        init_body = text.split("void function PP_MV2_Init()", 1)[1].split("}", 1)[0]
        respawn_body = text.split(
            "void function PP_MV2_OnRespawn( entity player )", 1)[1].split("}", 1)[0]
        self.assertNotIn("thread PP_MV2", init_body)
        self.assertNotIn("PP_MV2_StartSegment", init_body)
        self.assertNotIn("thread PP_MV2", respawn_body)
        self.assertNotIn("PP_MV2_StartCommand", respawn_body)
        self.assertNotIn("PP_MV2_StartSegment", respawn_body)
        self.assertIn("AddCallback_OnPlayerRespawned( PP_MV2_OnRespawn )", init_body)


if __name__ == "__main__":
    unittest.main()
