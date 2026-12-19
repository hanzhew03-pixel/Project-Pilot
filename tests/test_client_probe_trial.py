import hashlib
import json
import os
from pathlib import Path
import stat
from unittest.mock import patch
import tempfile
import unittest

from tools import client_probe_trial as trial

ROUND = "0123456789abcdef0123456789abcdef"
SECOND = 1_000_000_000

SUCCESS_LINE = (
    "PP_CLIENT_PROBE_V3 " + ROUND +
    " source=client reason=complete saw_prematch=1 saw_dropship=1 "
    "saw_playing=1 saw_detached=1 wait_wakes=40 wait_resets=2 wait_stable=32 "
    "formal_wakes=201 formal_reads=201 intervals=200 positive_intervals=198 "
    "zero_intervals=2 pos_reads=201 vel_reads=201 grounded_reads=201 "
    "time_reads=201 grounded_true=201 zero_run_max=1 time_first=1.000000 "
    "time_last=20.800000 dt_min=0.000000 dt_max=0.100000\n"
)
FAILURE_LINE = (
    "PP_CLIENT_PROBE_V3 " + ROUND +
    " source=client reason=prematch_missing saw_prematch=0 saw_dropship=0 "
    "saw_playing=0 saw_detached=0 wait_wakes=1 wait_resets=0 wait_stable=0 "
    "formal_wakes=0 formal_reads=0 intervals=0 positive_intervals=0 "
    "zero_intervals=0 pos_reads=0 vel_reads=0 grounded_reads=0 time_reads=0 "
    "grounded_true=0 zero_run_max=0 time_first=0.000000 time_last=0.000000 "
    "dt_min=0.000000 dt_max=0.000000\n"
)
DESTROYED_LINE = (
    "PP_CLIENT_PROBE_V3 " + ROUND +
    " source=client reason=destroyed saw_prematch=0 saw_dropship=0 "
    "saw_playing=0 saw_detached=0 wait_wakes=0 wait_resets=0 wait_stable=0 "
    "formal_wakes=0 formal_reads=0 intervals=0 positive_intervals=0 "
    "zero_intervals=0 pos_reads=0 vel_reads=0 grounded_reads=0 time_reads=0 "
    "grounded_true=0 zero_run_max=0 time_first=0.000000 time_last=0.000000 "
    "dt_min=0.000000 dt_max=0.000000\n"
)


class FakeClock:
    def __init__(self, start_ns=1_000 * SECOND):
        self.now = start_ns

    def __call__(self):
        return self.now

    def advance_s(self, seconds):
        self.now += int(seconds * SECOND)

    def advance_ns(self, ns):
        self.now += ns


class FakeProcess:
    def __init__(self, *, exit_on_quit=True, exit_code=0, initially_exited=False,
                 quit_error=False):
        self.exit_on_quit = exit_on_quit
        self.exit_code = exit_code
        self.confirmed = initially_exited
        self.quit_error = quit_error
        self.calls = 0

    def request_console_quit(self):
        self.calls += 1
        if self.quit_error:
            raise RuntimeError("synthetic quit failure")
        if self.exit_on_quit:
            self.confirmed = True

    def poll_exit(self):
        return self.confirmed, self.exit_code if self.confirmed else None


class FakeStopChannel:
    def __init__(self, *, clock=None, block_s=0, error=False):
        self.clock = clock
        self.block_s = block_s
        self.error = error
        self.commands = []

    def __call__(self, command):
        self.commands.append(command)
        if self.clock is not None and self.block_s:
            self.clock.advance_s(self.block_s)
        if self.error:
            raise RuntimeError("synthetic console stop failure")


class ClientProbeTrialTests(unittest.TestCase):
    def make(self, clock, process=None, round_id=ROUND, stop_channel=None):
        if process is None:
            process = FakeProcess()
        return trial.TrialSupervisor(round_id, process, clock,
                                     stop_channel=stop_channel), process

    def test_quit_spanning_deadline(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        sup.offer_output(SUCCESS_LINE)
        clock.advance_s(59)
        def quit_slowly():
            clock.advance_s(1)
            proc.confirmed = True
        proc.request_console_quit = quit_slowly
        result = sup.finish()
        self.assertEqual(result["outcome"], "deadline_exceeded")
        self.assertEqual(result["elapsed_ns"], 60 * SECOND)
        self.assertTrue(result["exit_confirmed"])

    def test_clock_failure_after_quit_is_final(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        sup.offer_output(SUCCESS_LINE)
        with patch.object(proc, "request_console_quit", side_effect=lambda: clock.advance_ns(-1)) as quit_mock:
            result = sup.finish()
            self.assertEqual(sup.finish(), result)
            quit_mock.assert_called_once()
            self.assertIn("clock_error", result["issues"])
            self.assertTrue(result["manual_required"])
            self.assertIsNone(result["elapsed_ns"])

    def test_failed_exit_poll_never_reissues_quit(self):
        for first in (True, False):
            sup, proc = self.make(FakeClock(), FakeProcess(exit_on_quit=False))
            with patch.object(proc, "poll_exit", side_effect=(
                    [OSError()] if first else [(False, None), OSError()])):
                result = sup.finish()
                self.assertEqual(sup.finish(), result)
                self.assertTrue(result["probe_stop_unconfirmed"])
                self.assertIn("exit_poll_error", result["issues"])
                self.assertEqual(proc.calls, 0 if first else 1)

    def test_partial_restore_reports_actual_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = trial.FixtureRehearsal(tmp, ROUND)
            fx.prepare()
            unlink = Path.unlink
            def stop_after_one(path):
                if len(list(Path(tmp).rglob("*.gnut"))) == 1:
                    raise PermissionError()
                unlink(path)
            with patch.object(Path, "unlink", stop_after_one):
                result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["reason"], "restore_error")
            self.assertEqual(result["files_deleted"], 1)
            self.assertEqual(result["dirs_removed"], 0)

    def test_external_hardlink_prevents_restore(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            fx = trial.FixtureRehearsal(tmp, ROUND)
            fx.prepare()
            os.link(fx.target / "mod.json", Path(other) / "alias")
            result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["reason"], "link_or_reparse")
            self.assertEqual(result["files_deleted"], 0)

    def test_success_flow_and_single_60s_deadline(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        start = clock.now
        self.assertEqual(sup.deadline_ns, start + 60 * SECOND)
        self.assertTrue(sup.note_prepare())
        clock.advance_s(8)
        self.assertTrue(sup.note_launch())
        clock.advance_s(4)
        self.assertTrue(sup.note_go())
        self.assertEqual(sup.remaining_ns(), 48 * SECOND)
        clock.advance_s(3)
        self.assertTrue(sup.offer_output(SUCCESS_LINE.encode("ascii")))
        clock.advance_ns(500_000_000)
        result = sup.finish()
        self.assertTrue(result["success"])
        self.assertEqual(result["outcome"], "success")
        self.assertEqual(result["summary_state"], "complete")
        self.assertTrue(result["summary"]["complete"])
        self.assertEqual(result["cleanup_requests"], 1)
        self.assertEqual(proc.calls, 1)
        self.assertTrue(result["exit_confirmed"])
        self.assertEqual(result["exit_code"], 0)
        self.assertFalse(result["manual_required"])
        self.assertEqual(result["risks"], [])
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["stage_offsets_ns"],
                         {"prepare": 0, "launch": 8 * SECOND, "go": 12 * SECOND})
        self.assertEqual(result["deadline_relative_ns"], 60 * SECOND)
        self.assertFalse(result["feedback_250ms_guard_applied"])
        self.assertEqual(result["elapsed_ns"], 15_500_000_000)
        serialized = json.dumps(result)
        self.assertNotIn(ROUND, serialized)
        self.assertNotIn('"round"', serialized)
        self.assertNotIn('"round_id"', serialized)

    def test_preparation_counts_against_same_deadline(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        deadline = sup.deadline_ns
        clock.advance_s(20)
        self.assertTrue(sup.note_prepare())
        clock.advance_s(10)
        self.assertTrue(sup.note_launch())
        clock.advance_s(5)
        self.assertTrue(sup.note_go())
        self.assertEqual(sup.deadline_ns, deadline)
        self.assertEqual(sup.remaining_ns(), 25 * SECOND)
        clock.advance_s(24.9)
        self.assertTrue(sup.offer_output(SUCCESS_LINE.encode()))
        clock.advance_s(0.05)
        result = sup.finish()
        self.assertTrue(result["success"])
        self.assertEqual(result["elapsed_ns"], 59_950_000_000)

        clock2 = FakeClock()
        sup2, proc2 = self.make(clock2)
        clock2.advance_s(60)
        self.assertFalse(sup2.note_go())
        self.assertFalse(sup2.offer_output(SUCCESS_LINE.encode()))
        result2 = sup2.finish()
        self.assertFalse(result2["success"])
        self.assertTrue(result2["expired"])
        self.assertEqual(result2["outcome"], "deadline_exceeded")
        self.assertIn("late_data_rejected", result2["issues"])
        self.assertIn("deadline_expired", result2["issues"])

    def test_probe_failure_summary_is_not_success(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        sup.note_go()
        clock.advance_s(2)
        sup.offer_output(FAILURE_LINE.encode())
        clock.advance_s(1)
        result = sup.finish()
        self.assertFalse(result["success"])
        self.assertEqual(result["outcome"], "probe_failed")
        self.assertEqual(result["summary_state"], "probe_failed")
        self.assertFalse(result["summary"]["complete"])
        self.assertEqual(result["summary"]["reason"], "prematch_missing")
        self.assertFalse(result["manual_required"])
        self.assertEqual(result["risks"], [])
        self.assertEqual(result["cleanup_requests"], 1)
        self.assertTrue(result["exit_confirmed"])

    def test_no_output_with_confirmed_exit(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        clock.advance_s(20)
        result = sup.finish()
        self.assertFalse(result["success"])
        self.assertEqual(result["outcome"], "missing_output")
        self.assertEqual(result["summary_state"], "missing")
        self.assertIsNone(result["summary"])
        self.assertIn("missing_output", result["issues"])
        self.assertTrue(result["exit_confirmed"])
        self.assertFalse(result["manual_required"])
        self.assertEqual(result["cleanup_requests"], 1)

    def test_stuck_at_deadline_unconfirmed_exit_and_probe_risk(self):
        clock = FakeClock()
        proc = FakeProcess(exit_on_quit=False)
        sup, proc = self.make(clock, proc)
        clock.advance_s(60)
        result = sup.finish()
        self.assertEqual(result["outcome"], "manual_unconfirmed_exit")
        self.assertTrue(result["manual_required"])
        self.assertTrue(result["expired"])
        self.assertFalse(result["exit_confirmed"])
        self.assertTrue(result["probe_stop_unconfirmed"])
        self.assertEqual(result["risks"], ["probe_stop_unconfirmed"])
        self.assertEqual(result["cleanup_requests"], 1)
        self.assertEqual(proc.calls, 1)
        for issue in ("deadline_expired", "missing_output", "exit_unconfirmed",
                      "probe_stop_unconfirmed"):
            self.assertIn(issue, result["issues"])
        again = sup.finish()
        self.assertEqual(again, result)
        self.assertEqual(proc.calls, 1)  # no cleanup retry

    def test_late_output_not_accepted_at_or_after_deadline(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        clock.advance_s(60)
        self.assertFalse(sup.offer_output(SUCCESS_LINE.encode()))
        self.assertEqual(sup.late_rejected_chunks, 1)
        result = sup.finish()
        self.assertFalse(result["success"])
        self.assertEqual(result["summary_state"], "missing")
        self.assertIsNone(result["summary"])
        self.assertEqual(result["outcome"], "deadline_exceeded")
        self.assertTrue(result["expired"])
        self.assertIn("late_data_rejected", result["issues"])

        clock2 = FakeClock()
        sup2, proc2 = self.make(clock2)
        clock2.advance_ns(60 * SECOND - 1)
        self.assertTrue(sup2.offer_output(SUCCESS_LINE.encode()))
        clock2.advance_ns(2)
        self.assertFalse(sup2.offer_output(FAILURE_LINE.encode()))
        result2 = sup2.finish()
        self.assertFalse(result2["success"])
        self.assertEqual(result2["outcome"], "deadline_exceeded")
        self.assertTrue(result2["summary"]["complete"])
        self.assertEqual(result2["late_rejected_chunks"], 1)

    def test_duplicate_failure_then_success_and_wrapped_failure_rejected(self):
        for raw in (
            SUCCESS_LINE + SUCCESS_LINE,
            FAILURE_LINE + SUCCESS_LINE,
            SUCCESS_LINE + FAILURE_LINE,
            FAILURE_LINE[:20] + "\n" + FAILURE_LINE[20:] + SUCCESS_LINE,
        ):
            with self.subTest(raw=raw[:50]):
                clock = FakeClock()
                sup, proc = self.make(clock)
                sup.offer_output(raw.encode())
                clock.advance_s(1)
                result = sup.finish()
                self.assertFalse(result["success"])
                self.assertEqual(result["summary_state"], "rejected")
                self.assertEqual(result["outcome"], "invalid_output")
                self.assertIsNone(result["summary"])
                self.assertFalse(result["manual_required"])
                self.assertTrue(result["exit_confirmed"])
                self.assertTrue(any(issue in result["issues"] for issue in (
                    "duplicate_or_failure_then_success", "split_or_malformed_marker",
                    "output_rejected")))

    def test_exit_unconfirmed_with_complete_summary_is_manual(self):
        clock = FakeClock()
        proc = FakeProcess(exit_on_quit=False)
        sup, proc = self.make(clock, proc)
        sup.offer_output(SUCCESS_LINE.encode())
        clock.advance_s(2)
        result = sup.finish()
        self.assertTrue(result["summary"]["complete"])
        self.assertEqual(result["summary_state"], "complete")
        self.assertFalse(result["success"])
        self.assertEqual(result["outcome"], "manual_unconfirmed_exit")
        self.assertTrue(result["manual_required"])
        self.assertTrue(result["reading_stopped_confirmed"])
        self.assertEqual(result["reading_stop_evidence"],
                         "client_terminal_summary:complete")
        self.assertFalse(result["probe_stop_unconfirmed"])
        self.assertTrue(result["process_exit_unconfirmed"])
        self.assertEqual(result["risks"], [])
        self.assertEqual(proc.calls, 1)
        sup.finish()
        self.assertEqual(proc.calls, 1)

    def test_nonzero_exit_and_quit_error_are_manual(self):
        clock = FakeClock()
        sup, proc = self.make(clock, FakeProcess(exit_on_quit=True, exit_code=2))
        sup.offer_output(SUCCESS_LINE.encode())
        clock.advance_s(1)
        result = sup.finish()
        self.assertFalse(result["success"])
        self.assertEqual(result["outcome"], "manual_nonzero_exit")
        self.assertTrue(result["manual_required"])
        self.assertTrue(result["exit_confirmed"])
        self.assertFalse(result["probe_stop_unconfirmed"])
        self.assertIn("exit_nonzero", result["issues"])

        clock2 = FakeClock()
        proc2 = FakeProcess(exit_on_quit=False, quit_error=True)
        sup2, proc2 = self.make(clock2, proc2)
        clock2.advance_s(5)
        result2 = sup2.finish()
        self.assertEqual(result2["outcome"], "manual_unconfirmed_exit")
        self.assertTrue(result2["manual_required"])
        self.assertEqual(result2["risks"], ["probe_stop_unconfirmed"])
        self.assertIn("console_quit_error", result2["issues"])
        self.assertEqual(proc2.calls, 1)

    def test_already_exited_needs_no_cleanup_and_no_os_kill(self):
        clock = FakeClock()
        proc = FakeProcess(initially_exited=True, exit_on_quit=True)
        sup, proc = self.make(clock, proc)
        sup.offer_output(SUCCESS_LINE.encode())
        result = sup.finish()
        self.assertTrue(result["success"])
        self.assertEqual(result["cleanup_requests"], 0)
        self.assertEqual(proc.calls, 0)
        source = Path(trial.__file__).read_text(encoding="utf-8")
        for forbidden in ("subprocess", "time.sleep", ".kill(", ".terminate(",
                          "Popen", "os._exit", "signal."):
            self.assertNotIn(forbidden, source)
        self.assertEqual(trial.DURATION_NS, 60 * SECOND)
        self.assertEqual(trial.FEEDBACK_GUARD_NS, 250_000_000)

    def test_fixture_template_manifest_restore_zero_residual(self):
        before = {name: hashlib.sha256(
            (trial.TEMPLATE_DIR / name).read_bytes()).hexdigest()
            for name in ("mod.json.txt", "pp_client_probe.gnut.txt")}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            prepared = fx.prepare()
            self.assertEqual(sorted(prepared["files"]),
                             ["mod.json", "mod/scripts/vscripts/pp_client_probe.gnut"])
            for base in (fx.staging, fx.target):
                script = (base / "mod/scripts/vscripts/pp_client_probe.gnut").read_bytes()
                self.assertIn(ROUND.encode("ascii"), script)
                self.assertNotIn(b"__ROUND__", script)
                manifest = (base / "mod.json").read_bytes()
                self.assertEqual(json.loads(manifest.decode("utf-8"))["Version"], "0.1.2")
                for rel in prepared["files"]:
                    data = (base / rel).read_bytes()
                    self.assertEqual(hashlib.sha256(data).hexdigest(),
                                     prepared["files"][rel]["sha256"])
            disk_manifest = json.loads(fx.manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(disk_manifest["files"], prepared["files"])
            result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["status"], "restored_zero_residual")
            self.assertFalse(result["manual_required"])
            self.assertFalse(result["residual"])
            self.assertFalse(result["probe_stop_unconfirmed"])
            self.assertEqual(result["files_deleted"], 5)
            self.assertGreater(result["dirs_removed"], 0)
            self.assertEqual(list(root.iterdir()), [])
        after = {name: hashlib.sha256(
            (trial.TEMPLATE_DIR / name).read_bytes()).hexdigest()
            for name in ("mod.json.txt", "pp_client_probe.gnut.txt")}
        self.assertEqual(before, after)

    def test_fixture_rejects_existing_target_and_reparse_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing = root / trial.TARGET_REL
            existing.mkdir(parents=True)
            sentinel = existing / "keep.txt"
            sentinel.write_text("keep", encoding="utf-8")
            fx = trial.FixtureRehearsal(root, ROUND)
            with self.assertRaisesRegex(trial.TrialError, "target already exists"):
                fx.prepare()
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            self.assertFalse((root / "staging").exists())
            self.assertFalse((root / trial.MANIFEST_NAME).exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing_file = root / trial.TARGET_REL
            existing_file.parent.mkdir(parents=True)
            existing_file.write_text("file-target", encoding="utf-8")
            fx = trial.FixtureRehearsal(root, ROUND)
            with self.assertRaisesRegex(trial.TrialError, "target already exists"):
                fx.prepare()
            self.assertEqual(existing_file.read_text(encoding="utf-8"), "file-target")
            self.assertFalse((root / "staging").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            with patch.object(trial, "_is_reparse",
                              side_effect=lambda p: Path(p) == root / "simulated_game"):
                with self.assertRaisesRegex(trial.TrialError, "link or reparse"):
                    fx.prepare()
            self.assertEqual(list(root.iterdir()), [])
            with patch.object(trial, "_is_reparse",
                              side_effect=lambda p: Path(p) == root):
                with self.assertRaisesRegex(trial.TrialError, "fixture root invalid"):
                    fx.prepare()
            self.assertEqual(list(root.iterdir()), [])

    def test_fixture_exit_unconfirmed_and_nonzero_preserve_scene(self):
        for confirmed, code, reason, risk in (
            (False, None, "exit_unconfirmed", True),
            (True, 2, "exit_nonzero", False),
        ):
            with self.subTest(confirmed=confirmed, code=code):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    fx = trial.FixtureRehearsal(root, ROUND)
                    fx.prepare()
                    snapshot = {p.relative_to(root): p.read_bytes()
                                for p in root.rglob("*") if p.is_file()}
                    result = fx.restore(exit_confirmed=confirmed, exit_code=code)
                    self.assertEqual(result["status"], "manual_preserve")
                    self.assertEqual(result["reason"], reason)
                    self.assertTrue(result["manual_required"])
                    self.assertTrue(result["residual"])
                    self.assertEqual(result["files_deleted"], 0)
                    self.assertEqual(result["dirs_removed"], 0)
                    self.assertEqual(result["probe_stop_unconfirmed"], risk)
                    self.assertEqual(result["risks"],
                                     ["probe_stop_unconfirmed"] if risk else [])
                    current = {p.relative_to(root): p.read_bytes()
                               for p in root.rglob("*") if p.is_file()}
                    self.assertEqual(current, snapshot)

    def test_fixture_content_unknown_or_manifest_changes_preserve_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            fx.prepare()
            target_script = fx.target / "mod/scripts/vscripts/pp_client_probe.gnut"
            target_script.write_bytes(target_script.read_bytes() + b"x")
            result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["status"], "manual_preserve")
            self.assertEqual(result["reason"], "content_modified")
            self.assertTrue(result["manual_required"])
            self.assertTrue(result["residual"])
            self.assertTrue(target_script.exists())
            self.assertTrue((fx.staging / "mod.json").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            fx.prepare()
            unknown = fx.target / "unknown.bin"
            unknown.write_bytes(b"unknown")
            result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["status"], "manual_preserve")
            self.assertEqual(result["reason"], "unexpected_content")
            self.assertTrue(result["manual_required"])
            self.assertEqual(unknown.read_bytes(), b"unknown")
            self.assertTrue((fx.target / "mod.json").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            fx.prepare()
            fx.manifest_path.write_bytes(fx.manifest_path.read_bytes() + b" ")
            result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["status"], "manual_preserve")
            self.assertEqual(result["reason"], "manifest_modified")
            self.assertTrue(fx.manifest_path.exists())
            self.assertTrue((fx.target / "mod.json").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = trial.FixtureRehearsal(root, ROUND)
            fx.prepare()
            target_script = fx.target / "mod/scripts/vscripts/pp_client_probe.gnut"
            snapshot = target_script.read_bytes()
            with patch.object(trial, "_is_reparse",
                              side_effect=lambda p: Path(p) == target_script):
                result = fx.restore(exit_confirmed=True, exit_code=0)
            self.assertEqual(result["status"], "manual_preserve")
            self.assertEqual(result["reason"], "link_or_reparse")
            self.assertEqual(target_script.read_bytes(), snapshot)
            self.assertTrue((fx.staging / "mod.json").exists())

    def test_fixture_rejects_real_windows_junction(self):
        if os.name != "nt":
            self.skipTest("Windows junction unavailable")
        try:
            import _winapi
        except ImportError:
            self.skipTest("Windows junction API unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "fixture"
            root.mkdir()
            outside = base / "outside"
            outside.mkdir()
            (outside / "keep.txt").write_text("keep", encoding="utf-8")
            junction = root / "simulated_game"
            try:
                _winapi.CreateJunction(str(outside), str(junction))
            except (AttributeError, OSError):
                self.skipTest("Windows junction creation unavailable")
            try:
                fx = trial.FixtureRehearsal(root, ROUND)
                with self.assertRaisesRegex(trial.TrialError, "link or reparse"):
                    fx.prepare()
                self.assertEqual((outside / "keep.txt").read_text(encoding="utf-8"), "keep")
                self.assertEqual(list(outside.iterdir()), [outside / "keep.txt"])
                self.assertFalse((root / "staging").exists())
            finally:
                try:
                    os.rmdir(junction)
                except OSError:
                    pass

    def test_conflicting_tail_invalidates_provisional_stop(self):
        for exited in (False, True):
            sup = trial.TrialSupervisor(ROUND, FakeProcess(exit_on_quit=exited), FakeClock())
            sup.offer_output(SUCCESS_LINE)
            self.assertFalse(sup.request_probe_stop())
            sup.offer_output(FAILURE_LINE)
            result = sup.finish()
            self.assertEqual(result["summary_state"], "rejected")
            self.assertFalse(result["success"])
            self.assertEqual(result["reading_stopped_confirmed"], exited)
            self.assertEqual(result["reading_stop_evidence"],
                             "process_exit_before_deadline" if exited else None)

    def test_stop_command_uses_frozen_global_destroy_and_existing_console(self):
        self.assertEqual(trial.STOP_COMMAND,
                         "script_client PP_ClientProbe_Destroy()")
        self.assertLessEqual(len(trial.STOP_COMMAND), 511)
        template = trial.TEMPLATE_DIR / "pp_client_probe.gnut.txt"
        script = template.read_text(encoding="utf-8")
        self.assertIn("global function PP_ClientProbe_Destroy", script)
        self.assertIn("PP_ClientProbe_Stop( \"destroyed\" )", script)
        self.assertIn("file.emitted = true\n    file.active = false\n    PP_ClientProbe_Emit( reason )",
                      script)
        self.assertGreaterEqual(script.count("if ( !file.active || file.emitted )"), 3)
        meta = json.loads((trial.TEMPLATE_DIR / "mod.json.txt").read_text(encoding="utf-8"))
        self.assertEqual(meta["Version"], "0.1.2")
        source = Path(trial.__file__).read_text(encoding="utf-8")
        for forbidden in ("SendInput", "keybd_event", "ctypes", "subprocess",
                          "stdin", "import time", "time.sleep"):
            self.assertNotIn(forbidden, source)

    def test_stop_request_without_terminal_marker_is_not_stop_proof(self):
        clock = FakeClock()
        channel = FakeStopChannel()
        sup, proc = self.make(clock, FakeProcess(exit_on_quit=False),
                              stop_channel=channel)
        sup.note_go()
        clock.advance_s(55)
        self.assertTrue(sup.request_probe_stop())
        self.assertEqual(channel.commands, [trial.STOP_COMMAND])
        clock.advance_s(1)
        self.assertFalse(sup.request_probe_stop())
        self.assertEqual(channel.commands, [trial.STOP_COMMAND])
        clock.advance_s(4)
        result = sup.finish()
        self.assertTrue(result["stop_request_sent"])
        self.assertEqual(result["stop_request_count"], 1)
        self.assertEqual(result["stop_request_offset_ns"], 55 * SECOND)
        self.assertEqual(result["stop_command"], trial.STOP_COMMAND)
        self.assertFalse(result["reading_stopped_confirmed"])
        self.assertIsNone(result["reading_stop_evidence"])
        self.assertTrue(result["probe_stop_unconfirmed"])
        self.assertTrue(result["process_exit_unconfirmed"])
        self.assertEqual(result["risks"], ["probe_stop_unconfirmed"])
        self.assertTrue(result["manual_required"])
        self.assertEqual(result["outcome"], "manual_unconfirmed_exit")
        self.assertEqual(result["cleanup_requests"], 1)
        self.assertEqual(proc.calls, 1)
        self.assertEqual(len(channel.commands), 1)
        self.assertNotIn(ROUND, json.dumps(result))

    def test_destroyed_marker_proves_read_stop_separate_from_process_exit(self):
        clock = FakeClock()
        channel = FakeStopChannel()
        sup, proc = self.make(clock, FakeProcess(exit_on_quit=False),
                              stop_channel=channel)
        sup.note_go()
        clock.advance_s(55)
        self.assertTrue(sup.request_probe_stop())
        clock.advance_s(1)
        self.assertTrue(sup.offer_output(DESTROYED_LINE.encode()))
        clock.advance_s(1)
        result = sup.finish()
        self.assertEqual(result["summary_state"], "probe_failed")
        self.assertEqual(result["summary"]["reason"], "destroyed")
        self.assertFalse(result["success"])
        self.assertTrue(result["reading_stopped_confirmed"])
        self.assertEqual(result["reading_stop_evidence"],
                         "client_terminal_summary:destroyed")
        self.assertFalse(result["probe_stop_unconfirmed"])
        self.assertEqual(result["risks"], [])
        self.assertTrue(result["process_exit_unconfirmed"])
        self.assertFalse(result["exit_confirmed"])
        self.assertTrue(result["manual_required"])
        self.assertEqual(result["outcome"], "manual_unconfirmed_exit")
        self.assertEqual(result["stop_request_count"], 1)
        self.assertEqual(len(channel.commands), 1)
        self.assertEqual(proc.calls, 1)

    def test_terminal_output_before_shutdown_skips_stop_request(self):
        for line, reason, outcome in (
            (SUCCESS_LINE, "complete", "success"),
            (FAILURE_LINE, "prematch_missing", "probe_failed"),
        ):
            with self.subTest(reason=reason):
                clock = FakeClock()
                channel = FakeStopChannel()
                sup, proc = self.make(clock, stop_channel=channel)
                sup.note_go()
                clock.advance_s(10)
                sup.offer_output(line.encode())
                clock.advance_s(45)
                self.assertFalse(sup.request_probe_stop())
                self.assertEqual(channel.commands, [])
                clock.advance_s(1)
                result = sup.finish()
                self.assertFalse(result["stop_request_sent"])
                self.assertEqual(result["stop_request_count"], 0)
                self.assertIsNone(result["stop_command"])
                self.assertTrue(result["reading_stopped_confirmed"])
                self.assertEqual(result["reading_stop_evidence"],
                                 "client_terminal_summary:" + reason)
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(result["cleanup_requests"], 1)
                self.assertEqual(proc.calls, 1)

    def test_blocked_stop_channel_expires_and_recovery_output_rejected(self):
        clock = FakeClock()
        channel = FakeStopChannel(clock=clock, block_s=5)
        sup, proc = self.make(clock, FakeProcess(exit_on_quit=False),
                              stop_channel=channel)
        sup.note_go()
        clock.advance_s(55)
        self.assertTrue(sup.request_probe_stop())
        self.assertTrue(sup.expired)
        self.assertEqual(sup.offer_output(DESTROYED_LINE.encode()), False)
        self.assertEqual(sup.offer_output(SUCCESS_LINE.encode()), False)
        self.assertEqual(sup.accepted_chunks, 0)
        self.assertFalse(sup.request_probe_stop())
        result = sup.finish()
        self.assertEqual(result["stop_request_count"], 1)
        self.assertEqual(len(channel.commands), 1)
        self.assertEqual(result["late_rejected_chunks"], 2)
        self.assertFalse(result["reading_stopped_confirmed"])
        self.assertTrue(result["probe_stop_unconfirmed"])
        self.assertEqual(result["risks"], ["probe_stop_unconfirmed"])
        self.assertEqual(result["summary_state"], "missing")
        self.assertIsNone(result["summary"])
        self.assertFalse(result["success"])
        self.assertTrue(result["manual_required"])
        self.assertIn("late_data_rejected", result["issues"])
        self.assertIn("deadline_expired", result["issues"])
        self.assertEqual(proc.calls, 1)

    def test_failed_stop_channel_is_not_retried_and_late_marker_cannot_help(self):
        clock = FakeClock()
        channel = FakeStopChannel(error=True)
        sup, proc = self.make(clock, FakeProcess(exit_on_quit=False),
                              stop_channel=channel)
        sup.note_go()
        clock.advance_s(55)
        self.assertFalse(sup.request_probe_stop())
        clock.advance_s(1)
        self.assertFalse(sup.request_probe_stop())
        self.assertEqual(len(channel.commands), 1)
        clock.advance_s(4)
        self.assertFalse(sup.offer_output(DESTROYED_LINE.encode()))
        result = sup.finish()
        self.assertEqual(result["stop_request_count"], 1)
        self.assertTrue(result["stop_request_error"])
        self.assertIn("console_stop_error", result["issues"])
        self.assertFalse(result["reading_stopped_confirmed"])
        self.assertTrue(result["probe_stop_unconfirmed"])
        self.assertEqual(result["risks"], ["probe_stop_unconfirmed"])
        self.assertEqual(result["late_rejected_chunks"], 1)
        self.assertFalse(result["success"])
        self.assertIsNone(result["summary"])
        self.assertEqual(len(channel.commands), 1)
        self.assertEqual(proc.calls, 1)

    def test_process_exit_before_deadline_is_separate_stop_evidence(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        sup.note_go()
        clock.advance_s(20)
        result = sup.finish()
        self.assertTrue(result["exit_confirmed"])
        self.assertEqual(result["cleanup_requests"], 1)
        self.assertFalse(result["stop_request_sent"])
        self.assertTrue(result["reading_stopped_confirmed"])
        self.assertEqual(result["reading_stop_evidence"],
                         "process_exit_before_deadline")
        self.assertFalse(result["probe_stop_unconfirmed"])
        self.assertFalse(result["process_exit_unconfirmed"])
        self.assertEqual(result["risks"], [])
        self.assertFalse(result["manual_required"])
        self.assertEqual(result["outcome"], "missing_output")

    def test_process_exit_at_deadline_without_summary_has_no_stop_proof(self):
        clock = FakeClock()
        sup, proc = self.make(clock)
        clock.advance_s(60)
        result = sup.finish()
        self.assertEqual(result["summary_state"], "missing")
        self.assertTrue(result["exit_confirmed"])
        self.assertEqual(result["outcome"], "deadline_exceeded")
        self.assertFalse(result["reading_stopped_confirmed"])
        self.assertTrue(result["probe_stop_unconfirmed"])
        self.assertEqual(result["risks"], ["probe_stop_unconfirmed"])
        self.assertTrue(result["manual_required"])

    def test_fixture_reparse_detection_uses_windows_attribute(self):
        fake_stat = type("S", (), {"st_file_attributes": 0x400})()
        with patch.object(trial.os, "lstat", return_value=fake_stat), \
                patch.object(trial.stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400), \
                patch.object(trial.os.path, "islink", return_value=False):
            self.assertTrue(trial._is_reparse("synthetic"))
        with patch.object(trial.os, "lstat", side_effect=OSError):
            self.assertFalse(trial._is_reparse("missing"))


if __name__ == "__main__":
    unittest.main()
