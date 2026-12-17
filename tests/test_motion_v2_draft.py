import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_motion_v2_draft as builder
from tools.build_motion_v2_draft import (
    EXPECTED_NAME,
    PLACEHOLDER,
    SCRIPT_NAME,
    STAGE_ROOT as DEFAULT_STAGE_ROOT,
    BuildError,
    build,
    main as build_main,
)
from tools.check_motion import check_motion
from tools.extract_motion import RAW_PREFIX, extract_motion, summarize_motion

ROOT = Path(__file__).resolve().parents[1]
DRAFT_DIR = ROOT / "northstar" / "drafts" / "motion_v2_0.1.0"
TOKEN_A = "0123456789abcdef0123456789abcdef"
TOKEN_B = "fedcba9876543210fedcba9876543210"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_line(kind, **fields):
    return RAW_PREFIX + json.dumps({"kind": kind, **fields}, separators=(",", ":"))


def base_row(i, **changes):
    row = dict(
        version=2, run_id="r", session="s", source="server", map="mp_angel_city",
        seq=i, time_s=i / 10, position=[0, 0, 10], velocity=[260, 0, 0],
        grounded=False, wall_running=False, forward=1, right=0,
        yaw_deg=None, pitch_deg=None, jump_down=False, crouch_down=None,
        crouched=False, sliding=None, channels=["jump"], events=[],
    )
    return {**row, **changes}


def simple_raw(batch, run_id, channels=("jump",), reason="stop", rows=None,
               session="sess-1"):
    channels = list(channels)
    if rows is None:
        rows = [dict(time_s=0.0), dict(time_s=0.1)]
    rows = [base_row(i, run_id=run_id, session=session, channels=channels,
                     **patch_fields) for i, patch_fields in enumerate(rows)]
    lines = [raw_line("batch_start", batch=batch, run_id=run_id,
                      source="server", map="mp_angel_city"),
             raw_line("segment_start", batch=batch, run_id=run_id,
                      session=session, segment=1, channels=channels)]
    for row in rows:
        lines.append(raw_line("frame", batch=batch, run_id=run_id,
                              session=session, segment=1, row=row))
    lines.append(raw_line("segment_end", batch=batch, run_id=run_id,
                          session=session, segment=1, count=len(rows),
                          last_seq=len(rows) - 1, reason=reason))
    if reason in ("rollover",):
        raise AssertionError("simple_raw is for terminal segments")
    lines.append(raw_line("batch_end", batch=batch, run_id=run_id,
                          segments=1, reason=reason))
    return lines


class MotionV2DraftTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.stage_root = Path(self.tmp.name) / "staging_root"
        override = patch.object(builder, "STAGE_ROOT", self.stage_root)
        override.start()
        self.addCleanup(override.stop)

    def source_hashes(self):
        return {name: sha256(DRAFT_DIR / name)
                for name in ("mod.json.txt", "pp_motion_v2.gnut.txt")}

    def test_default_stage_root_fresh_copy_and_text_only_layout(self):
        self.assertEqual(builder.DEFAULT_STAGE_ROOT,
                         ROOT / "logs" / "motion_v2_draft_staging")
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("logs/*", ignore)
        self.assertEqual(DEFAULT_STAGE_ROOT, builder.DEFAULT_STAGE_ROOT)

        before = self.source_hashes()
        result = build(TOKEN_A)
        self.assertEqual(result["version"], "0.1.0")
        self.assertEqual(result["token"], TOKEN_A)
        self.assertEqual(result["batch"], "m2b_" + TOKEN_A)
        self.assertEqual(result["run_id"], "m2r_" + TOKEN_A)
        self.assertEqual(sorted(result["files"]),
                         sorted([EXPECTED_NAME, SCRIPT_NAME]))
        out = self.stage_root / TOKEN_A
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         sorted([EXPECTED_NAME, SCRIPT_NAME]))
        self.assertFalse((out / "mod.json").exists())
        self.assertFalse((out / "mod").exists())
        for path in out.iterdir():
            self.assertIn(path.suffix, (".txt", ".json"))

        source_script = (DRAFT_DIR / SCRIPT_NAME).read_text(encoding="utf-8")
        script = (out / SCRIPT_NAME).read_text(encoding="utf-8")
        self.assertEqual(script, source_script.replace(PLACEHOLDER, TOKEN_A))
        self.assertNotIn(PLACEHOLDER, script)
        self.assertIn('const string PP_MV2_BATCH_TOKEN = "' + TOKEN_A + '"', script)
        expected = json.loads((out / EXPECTED_NAME).read_text(encoding="utf-8"))
        self.assertEqual(expected, {
            "batch": "m2b_" + TOKEN_A,
            "run_id": "m2r_" + TOKEN_A,
            "token": TOKEN_A,
            "source": "offline_generator",
        })
        self.assertEqual(result["files"][SCRIPT_NAME], sha256(out / SCRIPT_NAME))
        self.assertEqual(result["files"][EXPECTED_NAME], sha256(out / EXPECTED_NAME))
        self.assertEqual(before, self.source_hashes())
        self.assertTrue((self.stage_root / ".issued" / TOKEN_A).is_file())

        stdout = io.StringIO()
        with patch.object(builder.secrets, "token_hex", return_value=TOKEN_B), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(build_main([]), 0)
        cli = json.loads(stdout.getvalue())
        self.assertEqual(cli["token"], TOKEN_B)
        self.assertEqual(cli["batch"], "m2b_" + TOKEN_B)

    def test_invalid_tokens_include_placeholder_and_path_escapes(self):
        bad_tokens = (
            "", "0123456789ABCDEF0123456789abcdef",
            "0123456789abcdef0123456789abcde",
            "0123456789abcdef0123456789abcdef0",
            "g123456789abcdef0123456789abcdef", PLACEHOLDER,
            "0123456789abcdef0123456789abcde\n",
            "../" + "0" * 32, "a/" + "0" * 32,
            "C:\\mock_game\\R2Northstar\\mods\\probe", 123,
        )
        for token in bad_tokens:
            with self.subTest(token=token), self.assertRaisesRegex(BuildError, "invalid token"):
                build(token)
            self.assertFalse(self.stage_root.exists())
        with patch.object(builder.secrets, "token_hex", return_value="NOT-HEX"):
            with self.assertRaisesRegex(BuildError, "invalid token"):
                build()
        self.assertFalse(self.stage_root.exists())

    def test_reuse_rejected_even_after_directory_removed_and_no_overwrite(self):
        first = build(TOKEN_A)
        out = self.stage_root / TOKEN_A
        script_hash = sha256(out / SCRIPT_NAME)
        with self.assertRaisesRegex(BuildError, "token already used"):
            build(TOKEN_A)
        self.assertEqual(sha256(out / SCRIPT_NAME), script_hash)

        # Even deleting the temporary copy does not allow token reuse.
        (out / SCRIPT_NAME).unlink()
        (out / EXPECTED_NAME).unlink()
        out.rmdir()
        with self.assertRaisesRegex(BuildError, "token already used"):
            build(TOKEN_A)

        # Pre-existing non-marker output directory is refused without overwrite.
        stale = self.stage_root / TOKEN_B
        stale.mkdir()
        sentinel = stale / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(BuildError, "output path already exists"):
            build(TOKEN_B)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
        self.assertFalse((self.stage_root / ".issued" / TOKEN_B).exists())
        self.assertEqual(first["batch"], "m2b_" + TOKEN_A)

    def test_two_cold_starts_and_old_batch_rejected(self):
        # Round 1 fresh generated copy and its independent expected record.
        first = build(TOKEN_A)
        expected_a = json.loads(
            (self.stage_root / TOKEN_A / EXPECTED_NAME).read_text(encoding="utf-8"))
        raw_a = simple_raw(first["batch"], first["run_id"])
        self.assertEqual(len(extract_motion(raw_a, expected_a["batch"])), 1)

        # Round 2 simulates a cold restart with a fresh token while old raw log stays.
        second = build(TOKEN_B)
        expected_b = json.loads(
            (self.stage_root / TOKEN_B / EXPECTED_NAME).read_text(encoding="utf-8"))
        self.assertNotEqual(first["token"], second["token"])
        self.assertNotEqual(expected_a["batch"], expected_b["batch"])
        with self.assertRaisesRegex(ValueError, "批次不匹配"):
            extract_motion(raw_a, expected_b["batch"])
        raw_b = simple_raw(second["batch"], second["run_id"])
        self.assertEqual(len(extract_motion(raw_b, expected_b["batch"])), 1)

    def test_same_batch_wrong_run_rejected(self):
        raw = simple_raw("m2b_" + TOKEN_A, "m2r_" + TOKEN_B)
        with self.assertRaisesRegex(ValueError, "运行标识与独立批次不匹配"):
            extract_motion(raw, "m2b_" + TOKEN_A)

    def test_stop_event_same_tick_once_and_no_extra_zero_frame(self):
        raw = simple_raw(
            "m2b_" + TOKEN_A, "m2r_" + TOKEN_A, channels=("jump_press",),
            rows=[
                dict(time_s=0.0),
                dict(time_s=0.1, events=[
                    {"id": 0, "kind": "jump_press", "time_s": 0.1}]),
            ])
        report = summarize_motion(raw, "m2b_" + TOKEN_A)
        summary = report["checks"][0]
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["events"]["jump_press"], 1)
        self.assertEqual(summary["events"]["jump"], None)
        self.assertEqual(json.loads(extract_motion(raw, "m2b_" + TOKEN_A)[0][0])["events"], [])
        # Appending a catch-up zero-event frame after stop must not be accepted.
        bad = raw[:-1] + [
            raw_line("frame", batch="m2b_" + TOKEN_A, run_id="m2r_" + TOKEN_A,
                     session="sess-1", segment=1,
                     row=base_row(2, run_id="m2r_" + TOKEN_A, session="sess-1",
                                  channels=["jump_press"], time_s=0.2))
        ] + [raw[-1]]
        with self.assertRaises(ValueError):
            extract_motion(bad, "m2b_" + TOKEN_A)

    def test_rollover_boundary_time_and_event_counted_once(self):
        batch, run_id = "m2b_" + TOKEN_A, "m2r_" + TOKEN_A
        channels = ["wall_start"]
        seg1_rows = [
            base_row(0, run_id=run_id, session="sess-1", channels=channels, time_s=0.0),
            base_row(1, run_id=run_id, session="sess-1", channels=channels,
                     time_s=0.1, events=[{"id": 0, "kind": "wall_start", "time_s": 0.1}]),
        ]
        seg2_rows = [
            base_row(0, run_id=run_id, session="sess-2", channels=channels,
                     time_s=0.1),
            base_row(1, run_id=run_id, session="sess-2", channels=channels,
                     time_s=0.2),
        ]
        lines = [raw_line("batch_start", batch=batch, run_id=run_id,
                          source="server", map="mp_angel_city")]
        for index, session, rows, reason in (
            (1, "sess-1", seg1_rows, "rollover"),
            (2, "sess-2", seg2_rows, "stop"),
        ):
            lines.append(raw_line("segment_start", batch=batch, run_id=run_id,
                                  session=session, segment=index,
                                  channels=channels))
            for row in rows:
                lines.append(raw_line("frame", batch=batch, run_id=run_id,
                                      session=session, segment=index, row=row))
            lines.append(raw_line("segment_end", batch=batch, run_id=run_id,
                                  session=session, segment=index, count=len(rows),
                                  last_seq=len(rows) - 1, reason=reason))
        lines.append(raw_line("batch_end", batch=batch, run_id=run_id,
                              segments=2, reason="stop"))
        report = summarize_motion(lines, batch)
        first, second = report["checks"]
        self.assertEqual(first["events"]["wall_start"], 1)
        self.assertEqual(second["events"]["wall_start"], 0)
        self.assertEqual(json.loads(extract_motion(lines, batch)[1][0])["events"], [])
        self.assertEqual(json.loads(extract_motion(lines, batch)[1][0])["time_s"], 0.1)

    def test_invalid_player_and_incomplete_termination_reasons(self):
        batch, run_id = "m2b_" + TOKEN_A, "m2r_" + TOKEN_A
        raw = simple_raw(batch, run_id, reason="player_changed")
        self.assertEqual(summarize_motion(raw, batch)["segments"], 1)
        for reason in ("event_overflow", "event_loss"):
            bad = simple_raw(batch, run_id, reason=reason)
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                extract_motion(bad, batch)
        bad = simple_raw(batch, run_id, reason="stop")
        bad[-1] = bad[-1].replace('"reason":"stop"', '"reason":"respawn"')
        with self.assertRaisesRegex(ValueError, "批次与末段结束原因不一致"):
            extract_motion(bad, batch)

    def test_unverified_angles_null_and_pose_only_slide_hint(self):
        batch, run_id = "m2b_" + TOKEN_A, "m2r_" + TOKEN_A
        rows = []
        for i, t in enumerate((0.0, 0.1, 0.2)):
            rows.append(dict(
                time_s=t, grounded=True, wall_running=False,
                velocity=[300, 0, 0], crouch_down=None, crouched=True,
                sliding=None, yaw_deg=None, pitch_deg=None,
            ))
        raw = simple_raw(batch, run_id, rows=rows)
        summary = summarize_motion(raw, batch)["checks"][0]
        self.assertEqual(summary["missing"]["yaw_deg"], 3)
        self.assertEqual(summary["missing"]["pitch_deg"], 3)
        self.assertEqual(summary["candidate_yaw_pairs"], 0)
        self.assertIsNone(summary["mean_abs_yaw_delta_deg"])
        self.assertEqual(summary["slide_hints"]["held"],
                         {"observed_samples": 0, "runs": None})
        self.assertEqual(summary["slide_hints"]["pose_only"],
                         {"observed_samples": 3, "runs": 1})

        text = (DRAFT_DIR / SCRIPT_NAME).read_text(encoding="utf-8")
        self.assertIn('\\"yaw_deg\\":null,\\"pitch_deg\\":null', text)
        self.assertNotIn("EyeAngles", text)
        self.assertNotIn("while ( yaw", text)
        self.assertIn("crouch_down\\\":null", text)
        self.assertIn("sliding\\\":null", text)

    def test_long_line_truncation_and_failure_endings_rejected(self):
        batch, run_id = "m2b_" + TOKEN_A, "m2r_" + TOKEN_A
        events = [{"id": i, "kind": "jump", "time_s": 0.05} for i in range(32)]
        rows = [dict(time_s=0.0),
                dict(time_s=0.1, events=events)]
        raw = simple_raw(batch, run_id, channels=("jump",), rows=rows)
        long_frame = next(line for line in raw if '"kind":"frame"' in line
                          and '"seq":1' in line)
        self.assertGreater(len(long_frame), 1000)
        summary = summarize_motion(raw, batch)["checks"][0]
        self.assertEqual(summary["events"]["jump"], 32)
        truncated = raw.copy()
        truncated[truncated.index(long_frame)] = long_frame[:-3]
        with self.assertRaises(ValueError) as caught:
            extract_motion(truncated, batch)
        self.assertNotIn("jump", str(caught.exception))
        self.assertNotIn(batch, str(caught.exception))

    def test_draft_static_lifecycle_freshness_and_boundaries(self):
        text = (DRAFT_DIR / SCRIPT_NAME).read_text(encoding="utf-8")
        self.assertEqual(text.count(PLACEHOLDER), 1)
        for token in (
            "PP_MV2_TokenIsValid", "if ( file.active || file.used )",
            "PP_MV2_AttachCallbacks", "PP_MV2_DetachCallbacks",
            "RemovePlayerMovementEventCallback",
            "RemoveButtonPressedPlayerInputCallback",
            "PP_MV2_EventAllowed", "file.acceptingEvents",
            "PP_MV2_StopAccepting", "PP_MV2_FinalizeStopAt",
            "PP_MV2_FinalizeStopped", "PP_MV2_EndRun", "IsAlive",
            "event_overflow", "event_loss", "PP_MV2_MAX_PENDING_EVENTS",
            "\\\"yaw_deg\\\":null,\\\"pitch_deg\\\":null",
        ):
            self.assertIn(token, text)
        # No old restart-repeating identifiers or duplicate re-hook path.
        self.assertNotIn("file.generation", text)
        self.assertNotIn("startCount", text)
        self.assertNotIn("EyeAngles", text)
        self.assertNotIn("while ( yaw", text)
        # Registration failures are caught and flipped off individually.
        self.assertGreaterEqual(text.count("catch ( ex )"), 12)
        # Stop finalizer must not call EmitFrame unconditionally.
        stop_body = text.split(
            "void function PP_MV2_StopCommand()", 1)[1].split("}", 1)[0]
        self.assertIn("PP_MV2_StopAccepting", stop_body)
        self.assertIn("PP_MV2_FinalizeStopAt", stop_body)
        self.assertNotIn("PP_MV2_EmitFrame", stop_body)
        # Stopped/invalid finalizer emits no catch-up frame; cleanup failure is explicit.
        stopped_body = text.split(
            "void function PP_MV2_FinalizeStopped()", 1)[1].split("\n}", 1)[0]
        self.assertNotIn("PP_MV2_EmitFrame", stopped_body)
        self.assertIn("event_loss", stopped_body)
        # Respawn/destroy never start a thread; initial command does not sample twice.
        respawn_body = text.split(
            "void function PP_MV2_OnRespawn( entity player )", 1)[1].split("\n}", 1)[0]
        self.assertNotIn("thread", respawn_body)
        self.assertNotIn("PP_MV2_StartCommand", respawn_body)
        destroy_body = text.split(
            "void function PP_MV2_Destroy()", 1)[1].split("\n}", 1)[0]
        self.assertIn("PP_MV2_DetachCallbacks", destroy_body)
        # Generated temporary copy still has no loadable layout and only .txt/.json.
        result = build(TOKEN_A)
        out = self.stage_root / TOKEN_A
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         sorted([EXPECTED_NAME, SCRIPT_NAME]))
        self.assertNotIn("mod/scripts", str(out).replace("\\", "/"))
        self.assertEqual(result["batch"], "m2b_" + TOKEN_A)


if __name__ == "__main__":
    unittest.main()
