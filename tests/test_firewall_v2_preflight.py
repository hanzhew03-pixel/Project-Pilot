"""Offline tests for locked Git-object preflight and exclusive attempt registration."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tools import firewall_v2_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
GIT = shutil.which("git")
POWERSHELL = shutil.which("powershell")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PUBLIC_DIR = os.environ.get("PUBLIC", r"C:\Users\Public")


def git_run(args, cwd, binary=False):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    return subprocess.run(
        [GIT] + list(args), cwd=str(cwd), capture_output=True, env=env,
        check=True, text=not binary,
    )


def make_temp_repo(parent, leaf, files):
    repo = Path(parent) / leaf
    repo.mkdir(parents=True)
    git_run(["init", "--quiet"], repo)
    for rel, data in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        git_run(["add", rel], repo)
    git_run([
        "-c", "user.name=Probe", "-c", "user.email=probe@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "probe",
    ], repo)
    commit = git_run(["rev-parse", "HEAD"], repo).stdout.strip()
    return repo, commit


def is_ascii(text):
    return all(ord(ch) < 128 for ch in text)


def public_base_available():
    if sys.platform != "win32" or not os.path.isdir(PUBLIC_DIR):
        return False
    if not is_ascii(os.path.realpath(PUBLIC_DIR)):
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="pp_public_probe_", dir=PUBLIC_DIR):
            return True
    except OSError:
        return False


class PreflightBlobTests(unittest.TestCase):
    def test_real_repo_locked_object_ok_and_cli_sanitized(self):
        result = preflight.verify_locked_candidate(ROOT)
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["full_bytes"], 42271)
        self.assertEqual(
            result["full_sha256"],
            "b74815e30e004d04193b31709e61dbcef5069119e762dec2bf9ad7c42ab81a6f",
        )
        self.assertEqual(
            result["blocks"],
            [
                {"index": 1, "name": "parent", "chars": 2566, "bytes": 2740,
                 "sha256": "f515e6314ebad6a45e376d43461b73ea55c89806d42e786305ee88f4a076b423"},
                {"index": 2, "name": "main", "chars": 16900, "bytes": 16900,
                 "sha256": "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5"},
                {"index": 3, "name": "recovery", "chars": 9024, "bytes": 9024,
                 "sha256": "c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464"},
            ],
        )
        self.assertEqual(set(result), {"ok", "status", "full_bytes", "full_sha256", "blocks"})
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = preflight.main([])
        self.assertEqual(code, 0)
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(json.loads(out.getvalue()), result)
        self.assertNotIn(str(ROOT), out.getvalue())
        self.assertNotIn(preflight.CANDIDATE_PATH, out.getvalue())
        self.assertNotIn("powershell", out.getvalue().lower())

    def test_git_nonzero_and_errors_return_fixed_status_without_leaks(self):
        sentinel = b"C:\\secret\\private-path\\fatal stderr"
        completed = subprocess.CompletedProcess(
            ["git"], 128, stdout=b"private content", stderr=sentinel
        )
        with mock.patch.object(preflight.subprocess, "run", return_value=completed) as run_mock:
            result = preflight.verify_locked_candidate(ROOT)
        self.assertEqual(result, {"ok": False, "status": "git_failed"})
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("secret", json.dumps(result))
        called = run_mock.call_args
        self.assertIsInstance(called.args[0], list)
        self.assertEqual(
            called.args[0],
            ["git", "cat-file", "blob", f"{preflight.LOCKED_COMMIT}:{preflight.CANDIDATE_PATH}"],
        )
        self.assertFalse(called.kwargs["shell"])
        self.assertTrue(called.kwargs["capture_output"])
        self.assertFalse(called.kwargs["check"])
        self.assertEqual(called.kwargs["cwd"], str(ROOT))

        with mock.patch.object(preflight.subprocess, "run", side_effect=OSError("secret")):
            self.assertEqual(
                preflight.verify_locked_candidate(ROOT),
                {"ok": False, "status": "git_failed"},
            )

    def test_missing_object_returns_git_failed(self):
        with tempfile.TemporaryDirectory(prefix="pp_preflight_empty_") as folder:
            if GIT is None:
                self.skipTest("git unavailable")
            git_run(["init", "--quiet"], folder)
            result = preflight.verify_locked_candidate(folder)
            self.assertEqual(result, {"ok": False, "status": "git_failed"})
            self.assertNotIn(folder, json.dumps(result))

    def test_hash_mismatch_truncated_garbled_bom_and_block_errors(self):
        raw = git_run(
            ["cat-file", "blob", f"{preflight.LOCKED_COMMIT}:{preflight.CANDIDATE_PATH}"],
            ROOT, binary=True,
        ).stdout
        self.assertEqual(len(raw), 42271)
        self.assertEqual(
            preflight.verify_candidate_blob(raw[: len(raw) // 2]),
            {"ok": False, "status": "hash_mismatch"},
        )
        self.assertEqual(
            preflight.verify_candidate_blob(raw + b"x"),
            {"ok": False, "status": "hash_mismatch"},
        )
        self.assertEqual(
            preflight.verify_candidate_blob(b"\xff\xfe" + raw[2:]),
            {"ok": False, "status": "hash_mismatch"},
        )
        bad = b"\xff\xfeinvalid"
        with mock.patch.object(preflight, "FULL_BYTES", len(bad)), \
                mock.patch.object(preflight, "FULL_SHA256", hashlib.sha256(bad).hexdigest()):
            self.assertEqual(
                preflight.verify_candidate_blob(bad),
                {"ok": False, "status": "invalid_encoding"},
            )
        bom = b"\xef\xbb\xbf" + b"hello"
        with mock.patch.object(preflight, "FULL_BYTES", len(bom)), \
                mock.patch.object(preflight, "FULL_SHA256", hashlib.sha256(bom).hexdigest()):
            self.assertEqual(
                preflight.verify_candidate_blob(bom),
                {"ok": False, "status": "invalid_encoding"},
            )
        no_blocks = b"no fenced blocks here"
        with mock.patch.object(preflight, "FULL_BYTES", len(no_blocks)), \
                mock.patch.object(preflight, "FULL_SHA256", hashlib.sha256(no_blocks).hexdigest()):
            self.assertEqual(
                preflight.verify_candidate_blob(no_blocks),
                {"ok": False, "status": "block_count_invalid"},
            )
        wrong_blocks = (
            "```powershell\na\n```\n\n```powershell\nb\n```\n\n"
            "```powershell\nc\n```\n"
        ).encode("utf-8")
        with mock.patch.object(preflight, "FULL_BYTES", len(wrong_blocks)), \
                mock.patch.object(preflight, "FULL_SHA256", hashlib.sha256(wrong_blocks).hexdigest()):
            self.assertEqual(
                preflight.verify_candidate_blob(wrong_blocks),
                {"ok": False, "status": "block_mismatch"},
            )

    def test_temp_repo_worktree_change_still_uses_locked_git_object(self):
        raw = git_run(
            ["cat-file", "blob", f"{preflight.LOCKED_COMMIT}:{preflight.CANDIDATE_PATH}"],
            ROOT, binary=True,
        ).stdout
        with tempfile.TemporaryDirectory(prefix="pp_preflight_repo_") as folder:
            repo, commit = make_temp_repo(
                folder, "repo", {preflight.CANDIDATE_PATH: raw}
            )
            with mock.patch.object(preflight, "LOCKED_COMMIT", commit):
                ok = preflight.verify_locked_candidate(repo)
                self.assertTrue(ok["ok"])
                self.assertEqual(ok["status"], "ok")
                (repo / preflight.CANDIDATE_PATH).write_bytes(b"tampered worktree")
                after = preflight.verify_locked_candidate(repo)
                self.assertEqual(after, ok)
            # A repo whose committed object is different must fail hash check,
            # never silently fall back to worktree or HEAD.
            repo2, commit2 = make_temp_repo(
                folder, "repo2", {preflight.CANDIDATE_PATH: b"wrong object"}
            )
            with mock.patch.object(preflight, "LOCKED_COMMIT", commit2):
                self.assertEqual(
                    preflight.verify_locked_candidate(repo2),
                    {"ok": False, "status": "hash_mismatch"},
                )


class ParentPreflightIntegrationTests(unittest.TestCase):
    def actual_blob(self):
        return git_run(
            ["cat-file", "blob", f"{preflight.LOCKED_COMMIT}:{preflight.CANDIDATE_PATH}"],
            ROOT, binary=True,
        ).stdout

    def test_single_read_immutable_content_and_worktree_change(self):
        raw = self.actual_blob()
        with tempfile.TemporaryDirectory(prefix="pp_integration_repo_") as repo_base, \
                tempfile.TemporaryDirectory(prefix="pp_integration_attempts_") as attempts:
            repo, commit = make_temp_repo(
                repo_base, "repo", {preflight.CANDIDATE_PATH: raw}
            )
            captured = []
            endpoint_ids = []
            stop_calls = []
            endpoint_calls = []

            def stop_check():
                stop_calls.append(1)
                # Simulated post-verification worktree change must not affect source.
                (repo / preflight.CANDIDATE_PATH).write_bytes(b"tampered-after-verify")
                return False

            def endpoint(content, attempt_id):
                endpoint_calls.append(1)
                captured.append(content)
                endpoint_ids.append(attempt_id)
                (repo / preflight.CANDIDATE_PATH).write_bytes(b"tampered-at-endpoint")

            with mock.patch.object(preflight, "LOCKED_COMMIT", commit), \
                    mock.patch.object(
                        preflight.subprocess, "run", wraps=subprocess.run
                    ) as run_mock:
                result = preflight.run_parent_preflight(
                    repo, attempts, endpoint,
                    stop_check=stop_check,
                    attempt_id_factory=lambda: "1" * 32,
                )
            self.assertEqual(result["status"], "preflight_endpoint_reached")
            self.assertTrue(result["ok"])
            self.assertEqual(
                set(result),
                {"ok", "status", "full_bytes", "full_sha256", "blocks"},
            )
            self.assertNotIn("powershell", json.dumps(result).lower())
            self.assertNotIn("tampered", json.dumps(result))
            self.assertEqual(run_mock.call_count, 1)
            self.assertEqual(
                run_mock.call_args.args[0],
                ["git", "cat-file", "blob", f"{commit}:{preflight.CANDIDATE_PATH}"],
            )
            self.assertEqual(stop_calls, [1])
            self.assertEqual(endpoint_calls, [1])
            self.assertEqual(endpoint_ids, ["1" * 32])
            self.assertEqual(len(captured), 1)
            content = captured[0]
            self.assertEqual(content.raw_blob, raw)
            self.assertEqual(
                hashlib.sha256(content.raw_blob).hexdigest(),
                preflight.FULL_SHA256,
            )
            self.assertEqual(content.full_bytes, 42271)
            self.assertEqual(len(content.blocks), 3)
            self.assertEqual(content.blocks[1].sha256,
                             "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5")
            self.assertEqual(
                hashlib.sha256(content.blocks[1].text.encode("utf-8")).hexdigest(),
                content.blocks[1].sha256,
            )
            self.assertNotIn("```powershell", repr(content))
            with self.assertRaises((AttributeError, TypeError)):
                content.raw_blob = b"changed"
            with self.assertRaises((AttributeError, TypeError)):
                content.blocks[0].text = "changed"
            self.assertIsInstance(content.blocks, tuple)
            record = Path(attempts) / ("1" * 32 + ".json")
            self.assertTrue(record.exists())
            saved = json.loads(record.read_bytes())
            self.assertEqual(saved["attempt_id"], "1" * 32)
            self.assertEqual(saved["locked_commit"], commit)
            self.assertEqual(saved["state"], "attempting")

    def test_next_git_return_different_content_is_not_consumed(self):
        raw = self.actual_blob()
        first = subprocess.CompletedProcess(["git"], 0, stdout=raw, stderr=b"")
        second = subprocess.CompletedProcess(
            ["git"], 0,
            stdout=b"```powershell\ndifferent-later-content\n```\n",
            stderr=b"",
        )
        with tempfile.TemporaryDirectory(prefix="pp_integration_attempts_") as attempts:
            captured = []
            endpoint_ids = []

            def endpoint(content, attempt_id):
                captured.append(content)
                endpoint_ids.append(attempt_id)

            with tempfile.TemporaryDirectory(prefix="pp_integration_cwd_") as cwd:
                with mock.patch.object(
                    preflight.subprocess, "run", side_effect=[first, second]
                ) as run_mock:
                    result = preflight.run_parent_preflight(
                        cwd, attempts, endpoint,
                        stop_check=lambda: False,
                        attempt_id_factory=lambda: "2" * 32,
                    )
            self.assertEqual(result["status"], "preflight_endpoint_reached")
            self.assertEqual(run_mock.call_count, 1)
            self.assertEqual(len(captured), 1)
            self.assertEqual(endpoint_ids, ["2" * 32])
            self.assertEqual(captured[0].raw_blob, raw)
            self.assertEqual(
                hashlib.sha256(captured[0].blocks[1].text.encode("utf-8")).hexdigest(),
                "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5",
            )
            self.assertTrue((Path(attempts) / ("2" * 32 + ".json")).exists())

    def test_preflight_failure_stops_before_id_registration_and_endpoint(self):
        for status, completed in (
            ("git_failed", subprocess.CompletedProcess(
                ["git"], 128, stdout=b"", stderr=b"secret-path")),
            ("hash_mismatch", subprocess.CompletedProcess(
                ["git"], 0, stdout=b"wrong-content", stderr=b"")),
        ):
            with self.subTest(status=status), \
                    tempfile.TemporaryDirectory(prefix="pp_integration_attempts_") as attempts:
                id_factory = mock.Mock(side_effect=AssertionError("id generated"))
                stop_check = mock.Mock(return_value=False)
                endpoint = mock.Mock()
                with mock.patch.object(
                    preflight.subprocess, "run", return_value=completed
                ):
                    result = preflight.run_parent_preflight(
                        ROOT, attempts, endpoint,
                        stop_check=stop_check,
                        attempt_id_factory=id_factory,
                    )
                self.assertEqual(result, {"ok": False, "status": status})
                id_factory.assert_not_called()
                stop_check.assert_not_called()
                endpoint.assert_not_called()
                self.assertEqual(list(Path(attempts).iterdir()), [])

    def test_only_explicit_false_allows_endpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            for i, value in enumerate((None, 0, 1, 2, "", [], {}, True, False)):
                with self.subTest(index=i):
                    token = f"{i:032x}"
                    endpoint = mock.Mock()
                    result = preflight.run_parent_preflight(
                        ROOT, folder, endpoint, stop_check=lambda: value,
                        attempt_id_factory=lambda: token,
                    )
                    self.assertTrue((Path(folder) / (token + ".json")).is_file())
                    if value is False:
                        self.assertEqual(result["status"], "preflight_endpoint_reached")
                        endpoint.assert_called_once()
                    else:
                        self.assertEqual(result, {"ok": False, "status": "stopped"})
                        endpoint.assert_not_called()

    def test_duplicate_write_failure_stop_stop_exception_and_endpoint_failure(self):
        raw = self.actual_blob()
        completed = subprocess.CompletedProcess(["git"], 0, stdout=raw, stderr=b"")
        with tempfile.TemporaryDirectory(prefix="pp_integration_attempts_") as folder, \
                mock.patch.object(preflight.subprocess, "run", return_value=completed):
            attempts = Path(folder)

            # Duplicate ID: existing sentinel untouched and endpoint not reached.
            dup = "a" * 32
            sentinel = attempts / (dup + ".json")
            sentinel.write_text("sentinel\n", encoding="utf-8")
            endpoint = mock.Mock()
            stop_check = mock.Mock(return_value=False)
            result = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: dup,
            )
            self.assertEqual(result, {"ok": False, "status": "already_exists"})
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "sentinel\n")
            stop_check.assert_not_called()
            endpoint.assert_not_called()

            # STOP after registration: record retained, endpoint not reached.
            stop_id = "b" * 32
            endpoint = mock.Mock()
            stop_check = mock.Mock(return_value=True)
            result = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: stop_id,
            )
            self.assertEqual(result, {"ok": False, "status": "stopped"})
            self.assertTrue((attempts / (stop_id + ".json")).exists())
            stop_check.assert_called_once()
            endpoint.assert_not_called()

            # STOP check exception is treated as stop; record retained.
            exc_id = "f" * 32
            endpoint = mock.Mock()
            stop_check = mock.Mock(side_effect=RuntimeError("stop check failed"))
            result = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: exc_id,
            )
            self.assertEqual(result, {"ok": False, "status": "stopped"})
            self.assertTrue((attempts / (exc_id + ".json")).exists())
            endpoint.assert_not_called()

            # Missing directory: write failed, stop/endpoint not called.
            missing = Path(folder) / "missing_dir"
            endpoint = mock.Mock()
            stop_check = mock.Mock(return_value=False)
            result = preflight.run_parent_preflight(
                ROOT, missing, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: "c" * 32,
            )
            self.assertEqual(result, {"ok": False, "status": "write_failed"})
            self.assertFalse(missing.exists())
            stop_check.assert_not_called()
            endpoint.assert_not_called()

            # Sync failure leaves record reserved; same ID cannot be reused.
            sync_id = "d" * 32
            endpoint = mock.Mock()
            stop_check = mock.Mock(return_value=False)
            with mock.patch.object(preflight.os, "fsync", side_effect=OSError):
                result = preflight.run_parent_preflight(
                    ROOT, attempts, endpoint,
                    stop_check=stop_check,
                    attempt_id_factory=lambda: sync_id,
                )
            self.assertEqual(result, {"ok": False, "status": "write_failed"})
            self.assertTrue((attempts / (sync_id + ".json")).exists())
            stop_check.assert_not_called()
            endpoint.assert_not_called()
            again = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: sync_id,
            )
            self.assertEqual(again, {"ok": False, "status": "already_exists"})
            endpoint.assert_not_called()

            # Endpoint failure keeps record and blocks reuse.
            fail_id = "e" * 32
            endpoint = mock.Mock(side_effect=RuntimeError("harmless endpoint failed"))
            stop_check = mock.Mock(return_value=False)
            result = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: fail_id,
            )
            self.assertEqual(result, {"ok": False, "status": "endpoint_failed"})
            self.assertTrue((attempts / (fail_id + ".json")).exists())
            self.assertEqual(endpoint.call_count, 1)
            endpoint.reset_mock()
            again = preflight.run_parent_preflight(
                ROOT, attempts, endpoint,
                stop_check=stop_check,
                attempt_id_factory=lambda: fail_id,
            )
            self.assertEqual(again, {"ok": False, "status": "already_exists"})
            endpoint.assert_not_called()


class AttemptRegistrationTests(unittest.TestCase):
    def test_registration_order_exclusive_and_no_reuse(self):
        with tempfile.TemporaryDirectory(prefix="pp_attempt_dir_") as folder:
            id1 = "a" * 32
            id2 = "b" * 32
            id3 = "c" * 32
            id4 = "d" * 32
            record = {"state": "attempting", "locked_commit": preflight.LOCKED_COMMIT}
            order = []
            real_verify = preflight.verify_locked_candidate
            real_register = preflight.register_attempt_exclusive

            def verify_spy(repo):
                order.append("verify")
                return real_verify(repo)

            def register_spy(*args, **kwargs):
                order.append("register")
                return real_register(*args, **kwargs)

            with mock.patch.object(preflight, "verify_locked_candidate", verify_spy), \
                    mock.patch.object(preflight, "register_attempt_exclusive", register_spy):
                result = preflight.preflight_and_register(ROOT, folder, id1, record)
            self.assertEqual(result["status"], "preflight_registered")
            self.assertTrue(result["ok"])
            self.assertEqual(order, ["verify", "register"])
            path1 = Path(folder) / (id1 + ".json")
            original = path1.read_bytes()
            self.assertEqual(json.loads(original)["attempt_id"], id1)

            # Preflight failure must stop before creating any registration file.
            with mock.patch.object(
                preflight, "verify_locked_candidate",
                return_value={"ok": False, "status": "hash_mismatch"},
            ):
                failed = preflight.preflight_and_register(ROOT, folder, id2, record)
            self.assertEqual(failed, {"ok": False, "status": "hash_mismatch"})
            self.assertFalse((Path(folder) / (id2 + ".json")).exists())

            # A registered ID cannot be reused after a failure; file stays intact.
            after_failure = preflight.preflight_and_register(ROOT, folder, id1, record)
            self.assertEqual(after_failure, {"ok": False, "status": "already_exists"})
            self.assertEqual(path1.read_bytes(), original)
            # A fresh fictional ID still registers normally.
            fresh = preflight.preflight_and_register(ROOT, folder, id3, record)
            self.assertEqual(fresh["status"], "preflight_registered")
            self.assertTrue((Path(folder) / (id3 + ".json")).exists())

            # Exclusive failure must not overwrite or continue.
            sentinel = Path(folder) / (id4 + ".json")
            sentinel.write_text("existing-sentinel\n", encoding="utf-8")
            stopped = preflight.preflight_and_register(ROOT, folder, id4, record)
            self.assertEqual(stopped, {"ok": False, "status": "already_exists"})
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing-sentinel\n")
            self.assertEqual(
                preflight.register_attempt_exclusive(folder, "bad", record),
                {"ok": False, "status": "invalid_attempt_id"},
            )
            self.assertEqual(
                preflight.register_attempt_exclusive(folder, "e" * 32, ["bad"]),
                {"ok": False, "status": "invalid_record"},
            )
            new_id = preflight.new_attempt_id()
            self.assertRegex(new_id, r"\A[0-9a-f]{32}\Z")
            self.assertNotEqual(new_id, preflight.new_attempt_id())

    def test_registration_binds_identity_before_creating_file(self):
        with tempfile.TemporaryDirectory() as folder:
            token = "a" * 32
            for record in ({"attempt_id": "b" * 32}, {"locked_commit": "wrong"},
                           {"attempt_id": None}, {"note": chr(0xd800)},
                           {"note": float("nan")}):
                result = preflight.register_attempt_exclusive(folder, token, record)
                self.assertEqual(result, {"ok": False, "status": "invalid_record"})
                self.assertEqual(list(Path(folder).iterdir()), [])
            result = preflight.register_attempt_exclusive(folder, token, {"note": "中文"})
            self.assertTrue(result["ok"])
            data = json.loads((Path(folder) / (token + ".json")).read_bytes())
            self.assertEqual(data["attempt_id"], token)
            self.assertEqual(data["locked_commit"], preflight.LOCKED_COMMIT)
            self.assertEqual(data["note"], "中文")

    def test_sync_failure_keeps_attempt_reserved(self):
        with tempfile.TemporaryDirectory() as folder:
            token = "a" * 32
            with mock.patch.object(preflight.os, "fsync", side_effect=OSError):
                result = preflight.register_attempt_exclusive(folder, token)
            self.assertEqual(result, {"ok": False, "status": "write_failed"})
            result = preflight.register_attempt_exclusive(folder, token)
            self.assertEqual(result["status"], "already_exists")

    def test_registration_missing_directory_and_invalid_record(self):
        id1 = "f" * 32
        with tempfile.TemporaryDirectory(prefix="pp_attempt_missing_") as folder:
            missing = Path(folder) / "not-created"
            self.assertEqual(
                preflight.register_attempt_exclusive(missing, id1, {"state": "attempting"}),
                {"ok": False, "status": "write_failed"},
            )
            self.assertFalse(missing.exists())


@unittest.skipUnless(
    sys.platform == "win32" and GIT and POWERSHELL
    and Path(POWERSHELL).name.lower() == "powershell.exe"
    and public_base_available(),
    "Windows PowerShell 5.1 / ASCII public temp base unavailable",
)
class LegacyGitPathReproTests(unittest.TestCase):
    def test_old_logic_vs_new_preflight_across_path_shapes(self):
        candidate_raw = git_run(
            ["cat-file", "blob", f"{preflight.LOCKED_COMMIT}:{preflight.CANDIDATE_PATH}"],
            ROOT, binary=True,
        ).stdout
        harmless = (
            "```powershell\nWrite-Output 'harmless-1'\n```\n\n"
            "```powershell\nWrite-Output 'harmless-2'\n```\n\n"
            "```powershell\nWrite-Output 'harmless-3'\n```\n"
        )
        labels = {
            "english": "english_path",
            "chinese": "\u4e2d\u6587\u8def\u5f84",
            "space": "space path",
            "quote": "quote'O'Brien",
        }
        ps_tpl = r"""
$ErrorActionPreference = 'Stop'
$commit = '__COMMIT__'
$repo = (& git rev-parse --show-toplevel).Trim()
$revExit = $LASTEXITCODE
$doc = (& git -C $repo show ($commit + ':harmless.md')) -join "`n"
$showExit = $LASTEXITCODE
$blocks = [regex]::Matches($doc, '(?s)```powershell\r?\n(.*?)\r?\n```')
Write-Output ("REV_EXIT=" + $revExit)
Write-Output ("SHOW_EXIT=" + $showExit)
Write-Output ("DOC_LEN=" + $doc.Length)
Write-Output ("BLOCKS=" + $blocks.Count)
Write-Output ("CP=" + [Console]::OutputEncoding.CodePage)
"""
        ps_utf8_tpl = "[Console]::OutputEncoding = [Text.Encoding]::UTF8\n" + ps_tpl
        base = tempfile.mkdtemp(prefix="pp_v2_paths_", dir=PUBLIC_DIR)
        try:
            for label, leaf in labels.items():
                repo, commit = make_temp_repo(base, leaf, {
                    "harmless.md": harmless.encode("utf-8"),
                    preflight.CANDIDATE_PATH: candidate_raw,
                })
                default_run = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     ps_tpl.replace("__COMMIT__", commit)],
                    cwd=str(repo), capture_output=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                    creationflags=CREATE_NO_WINDOW,
                )
                fields = dict(
                    line.split("=", 1)
                    for line in default_run.stdout.decode("ascii", "replace").splitlines()
                    if "=" in line
                )
                utf8_run = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     ps_utf8_tpl.replace("__COMMIT__", commit)],
                    cwd=str(repo), capture_output=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                    creationflags=CREATE_NO_WINDOW,
                )
                utf8_fields = dict(
                    line.split("=", 1)
                    for line in utf8_run.stdout.decode("ascii", "replace").splitlines()
                    if "=" in line
                )
                raw_rev = git_run(["rev-parse", "--show-toplevel"], repo, binary=True).stdout.strip()
                utf8_ok = False
                utf8_match = False
                cp936_ok = False
                cp936_match = False
                try:
                    decoded = raw_rev.decode("utf-8")
                    utf8_ok = True
                    utf8_match = (
                        os.path.normcase(os.path.realpath(decoded))
                        == os.path.normcase(os.path.realpath(str(repo)))
                    )
                except UnicodeDecodeError:
                    pass
                try:
                    decoded_cp = raw_rev.decode("cp936")
                    cp936_ok = True
                    cp936_match = (
                        os.path.normcase(os.path.realpath(decoded_cp))
                        == os.path.normcase(os.path.realpath(str(repo)))
                    )
                except UnicodeDecodeError:
                    pass
                raw_show = git_run(
                    ["show", f"{commit}:harmless.md"], repo, binary=True
                ).stdout
                raw_blocks = len(re.findall(rb"```powershell\r?\n.*?\r?\n```", raw_show, re.S))
                with self.subTest(case=label):
                    self.assertEqual(raw_blocks, 3)
                    self.assertEqual(len(raw_show), 134)
                    self.assertTrue(utf8_ok)
                    self.assertTrue(utf8_match)
                    self.assertEqual(fields.get("REV_EXIT"), "0")
                    self.assertEqual(fields.get("CP"), "936")
                    if label == "chinese":
                        self.assertNotEqual(fields.get("SHOW_EXIT"), "0")
                        self.assertEqual(fields.get("DOC_LEN"), "0")
                        self.assertEqual(fields.get("BLOCKS"), "0")
                        self.assertFalse(cp936_ok)
                        self.assertFalse(cp936_match)
                        self.assertEqual(utf8_fields.get("SHOW_EXIT"), "0")
                        self.assertEqual(utf8_fields.get("DOC_LEN"), "133")
                        self.assertEqual(utf8_fields.get("BLOCKS"), "3")
                    else:
                        self.assertEqual(fields.get("SHOW_EXIT"), "0")
                        self.assertEqual(fields.get("DOC_LEN"), "133")
                        self.assertEqual(fields.get("BLOCKS"), "3")
                        self.assertTrue(cp936_ok)
                        self.assertTrue(cp936_match)
                        self.assertEqual(utf8_fields.get("SHOW_EXIT"), "0")
                        self.assertEqual(utf8_fields.get("BLOCKS"), "3")
                    # New Python preflight reads the locked object with cwd=repo.
                    with mock.patch.object(preflight, "LOCKED_COMMIT", commit):
                        new_result = preflight.verify_locked_candidate(repo)
                        self.assertTrue(new_result["ok"])
                        self.assertEqual(new_result["status"], "ok")
                        self.assertEqual(new_result["full_bytes"], 42271)
                        # Parent integration flow on the same path labels.
                        attempts_dir = Path(base) / ("attempts_" + label)
                        attempts_dir.mkdir(parents=True, exist_ok=True)
                        captured = []
                        endpoint_ids = []

                        def endpoint(content, attempt_id):
                            captured.append(content)
                            endpoint_ids.append(attempt_id)

                        flow = preflight.run_parent_preflight(
                            repo, attempts_dir, endpoint,
                            stop_check=lambda: False,
                            attempt_id_factory=lambda: "9" * 32,
                        )
                        self.assertEqual(flow["status"], "preflight_endpoint_reached")
                        self.assertEqual(len(captured), 1)
                        self.assertEqual(endpoint_ids, ["9" * 32])
                        self.assertEqual(
                            hashlib.sha256(captured[0].raw_blob).hexdigest(),
                            preflight.FULL_SHA256,
                        )
        finally:
            shutil.rmtree(base, ignore_errors=True)


BASE_BODY = "# 64 R-004-55\nsynthetic instruction"
BASE_HASH = hashlib.sha256(BASE_BODY.encode("utf-8")).hexdigest()


class MailboxFixture:
    def __init__(self, parent):
        self.remote = Path(parent) / "remote"
        self.local = Path(parent) / "local"
        git_run(["init", "--quiet", "-b", "main", str(self.remote)], parent)
        (self.remote / "communication").mkdir(parents=True)
        self.publish(BASE_BODY)
        git_run(["clone", "--quiet", str(self.remote), str(self.local)], parent)

    def publish(self, body, *, status=None, stop=False):
        if status is None:
            status = {
                "request": "R-004-55", "received": 64,
                "state": "active", "holds": [],
            }
        comm = self.remote / "communication"
        (comm / "STATUS.json").write_bytes(
            (json.dumps(status) + "\n").encode("utf-8")
        )
        (comm / "TO_DEEPSEEK.md").write_bytes(body.encode("utf-8"))
        stop_path = comm / "STOP.md"
        if stop:
            stop_path.write_bytes(b"halt\n")
        elif stop_path.exists():
            stop_path.unlink()
        git_run(["add", "-A", "communication"], self.remote)
        git_run([
            "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "publish",
        ], self.remote)
        return hashlib.sha256(body.encode("utf-8")).hexdigest()


@unittest.skipUnless(GIT is not None, "git unavailable")
class MailboxClearanceTests(unittest.TestCase):
    def test_normal_clear_is_strict_false_and_generic_helpers_not_used(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(
                preflight._mailbox, "poll",
                side_effect=AssertionError("generic poll used"),
            ), mock.patch.object(
                preflight._mailbox, "inspect",
                side_effect=AssertionError("generic inspect used"),
            ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                result = preflight.mailbox_clearance_check(
                    fixture.local, "R-004-55", 64, BASE_HASH
                )
            self.assertIs(type(result), bool)
            self.assertIs(result, False)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")
            for args in (
                ("bad request", 64, BASE_HASH),
                ("R-004-55", 0, BASE_HASH),
                ("R-004-55", True, BASE_HASH),
                ("R-004-55", 64, "A" * 64),
                ("R-004-55", 64, "short"),
            ):
                with self.subTest(args=args[:2]):
                    self.assertIs(
                        preflight.mailbox_clearance_check(fixture.local, *args),
                        True,
                    )

    def test_abnormal_mailbox_snapshots_stop_strictly(self):
        cases = []

        def add(name, setup):
            cases.append((name, setup))

        add("stop_file", lambda f: (f.publish(BASE_BODY, stop=True),))
        add("same_seq_body_changed", lambda f: (f.publish(
            "# 64 R-004-55\nchanged body"),))
        add("old_instruction", lambda f: (f.publish(
            "# 63 R-004-55\nold instruction"),))
        add("new_instruction_header", lambda f: (f.publish(
            "# 65 R-004-55\nnew instruction"),))
        add("received_newer", lambda f: (f.publish(
            BASE_BODY, status={"request": "R-004-55", "received": 65,
                               "state": "active", "holds": []}),))
        add("received_older", lambda f: (f.publish(
            BASE_BODY, status={"request": "R-004-55", "received": 63,
                               "state": "active", "holds": []}),))
        add("request_switched", lambda f: (f.publish(
            "# 64 R-004-99\nswitch",
            status={"request": "R-004-99", "received": 64,
                    "state": "active", "holds": []}),))
        add("header_request_mismatch", lambda f: (f.publish(
            "# 64 R-004-99\nheader switch",
            status={"request": "R-004-55", "received": 64,
                    "state": "active", "holds": []}),))
        for state in ("waiting", "received", "done", "blocked"):
            add("non_active_" + state, lambda f, state=state: (f.publish(
                BASE_BODY, status={"request": "R-004-55", "received": 64,
                                   "state": state, "holds": []}),))
        add("missing_state", lambda f: (f.publish(
            BASE_BODY, status={"request": "R-004-55", "received": 64,
                               "holds": []}),))
        for label, holds in (
            ("nonempty", ["R-004-40"]),
            ("null", None),
            ("string", ""),
            ("dict", {}),
        ):
            add("holds_" + label, lambda f, holds=holds: (f.publish(
                BASE_BODY, status={"request": "R-004-55", "received": 64,
                                   "state": "active", "holds": holds}),))
        add("holds_missing", lambda f: (f.publish(
            BASE_BODY, status={"request": "R-004-55", "received": 64,
                               "state": "active"}),))
        add("malformed_body", lambda f: (f.publish("not an instruction header"),))
        add("empty_message", lambda f: (f.publish("# 64 R-004-55\n"),))
        add("bad_status_json", lambda f: (
            (f.remote / "communication" / "STATUS.json").write_bytes(b"not-json\n"),
            git_run(["add", "-A", "communication"], f.remote),
            git_run(["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "bad"],
                    f.remote),
        ))

        for name, setup in cases:
            with self.subTest(case=name), \
                    tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
                fixture = MailboxFixture(folder)
                setup(fixture)
                # Use a fresh temporary origin; never touch the real mailbox.
                result = preflight.mailbox_clearance_check(
                    fixture.local, "R-004-55", 64, BASE_HASH
                )
                self.assertIs(type(result), bool)
                self.assertIs(result, True)

    def test_ambiguous_or_invalid_status_cannot_clear(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            status = fixture.remote / "communication" / "STATUS.json"
            valid = status.read_bytes()
            for prefix in (b'"holds":["R-004-40"]', b'"state":"blocked"',
                           b'"received":63', b'"request":"R-004-54"',
                           b'"checkpoint":NaN'):
                with self.subTest(prefix=prefix):
                    status.write_bytes(b"{" + prefix + b"," + valid[1:])
                    git_run(["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                             "-c", "commit.gpgsign=false", "commit", "-qam", "invalid"],
                            fixture.remote)
                    self.assertIs(preflight.mailbox_clearance_check(
                        fixture.local, "R-004-55", 64, BASE_HASH
                    ), True)

    def test_sync_failure_and_timeout_stop_strictly(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            missing = Path(folder) / "missing_remote"
            git_run(["remote", "set-url", "origin", str(missing)], fixture.local)
            result = preflight.mailbox_clearance_check(
                fixture.local, "R-004-55", 64, BASE_HASH
            )
            self.assertIs(type(result), bool)
            self.assertIs(result, True)
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            with mock.patch.object(
                preflight._mailbox, "git",
                side_effect=subprocess.TimeoutExpired("git", 20),
            ):
                result = preflight.mailbox_clearance_check(
                    fixture.local, "R-004-55", 64, BASE_HASH
                )
            self.assertIs(type(result), bool)
            self.assertIs(result, True)

    def test_integration_reaches_endpoint_only_with_registered_id(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            attempts = Path(folder) / "attempts"
            attempts.mkdir()
            candidate = object()
            summary = {
                "ok": True, "status": "ok", "full_bytes": 42271,
                "full_sha256": preflight.FULL_SHA256, "blocks": [],
            }
            endpoint_records = []

            def endpoint(content, attempt_id):
                endpoint_records.append((content, attempt_id))

            factory = mock.Mock(return_value="a" * 32)
            stop_check = preflight.make_mailbox_stop_check(
                fixture.local, "R-004-55", 64, BASE_HASH
            )
            with mock.patch.object(
                preflight, "_load_verified_candidate",
                return_value=(candidate, summary),
            ):
                result = preflight.run_parent_preflight(
                    ROOT, attempts, endpoint,
                    stop_check=stop_check, attempt_id_factory=factory,
                )
            self.assertEqual(result["status"], "preflight_endpoint_reached")
            self.assertTrue(result["ok"])
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(endpoint_records, [(candidate, "a" * 32)])
            saved = json.loads((attempts / ("a" * 32 + ".json")).read_bytes())
            self.assertEqual(saved["attempt_id"], "a" * 32)
            self.assertNotIn(str(fixture.local), json.dumps(result))
            self.assertNotIn(BASE_BODY, json.dumps(result))

    def test_registered_attempt_retained_when_clearance_pauses(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = MailboxFixture(folder)
            fixture.publish(BASE_BODY, stop=True)
            attempts = Path(folder) / "attempts"
            attempts.mkdir()
            candidate = object()
            summary = {
                "ok": True, "status": "ok", "full_bytes": 42271,
                "full_sha256": preflight.FULL_SHA256, "blocks": [],
            }
            endpoint = mock.Mock()
            factory = mock.Mock(return_value="b" * 32)
            stop_check = preflight.make_mailbox_stop_check(
                fixture.local, "R-004-55", 64, BASE_HASH
            )
            with mock.patch.object(
                preflight, "_load_verified_candidate",
                return_value=(candidate, summary),
            ):
                result = preflight.run_parent_preflight(
                    ROOT, attempts, endpoint,
                    stop_check=stop_check, attempt_id_factory=factory,
                )
            self.assertEqual(result, {"ok": False, "status": "stopped"})
            self.assertEqual(factory.call_count, 1)
            endpoint.assert_not_called()
            saved_path = attempts / ("b" * 32 + ".json")
            self.assertTrue(saved_path.exists())
            saved = json.loads(saved_path.read_bytes())
            self.assertEqual(saved["attempt_id"], "b" * 32)
            self.assertEqual(saved["state"], "attempting")


def commit_remote_state(remote, body, status=None, *, stop=False,
                        raw_status=None, extra_files=None):
    comm = remote / "communication"
    comm.mkdir(parents=True, exist_ok=True)
    if raw_status is not None:
        (comm / "STATUS.json").write_bytes(raw_status)
    else:
        (comm / "STATUS.json").write_bytes(
            (json.dumps(status) + "\n").encode("utf-8")
        )
    (comm / "TO_DEEPSEEK.md").write_bytes(body.encode("utf-8"))
    stop_path = comm / "STOP.md"
    if stop:
        stop_path.write_bytes(b"halt\n")
    elif stop_path.exists():
        stop_path.unlink()
    if extra_files:
        for rel, data in extra_files.items():
            target = remote / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    git_run(["add", "-A"], remote)
    git_run([
        "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "publish",
    ], remote)
    return git_run(["rev-parse", "HEAD"], remote).stdout.strip()


def write_test_receipt(local, sequence, request, source, *, raw=None):
    folder = Path(local) / ".pilot-local" / "receipts"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (str(sequence) + ".txt")
    if raw is None:
        raw = f"{request} {source}\n".encode("utf-8")
    target.write_bytes(raw)


def make_receipt_fixture(parent, *, request="T-1", sequence=1, body=None,
                         source_status=None, source_status_raw=None,
                         receipt_source=None, write_receipt_file=True,
                         publish_current=True, current_body=None,
                         current_status=None, source_files=None):
    remote = Path(parent) / "remote"
    local = Path(parent) / "local"
    git_run(["init", "--quiet", "-b", "main", str(remote)], parent)
    (remote / "communication").mkdir(parents=True)
    source_body = (
        body if body is not None
        else f"# {sequence} {request}\nclaim instruction"
    )
    if source_status is None:
        source_status = {
            "request": request, "received": sequence - 1,
            "state": "waiting", "holds": [],
        }
    source_commit = commit_remote_state(
        remote, source_body, source_status, raw_status=source_status_raw,
        extra_files=source_files,
    )
    git_run(["clone", "--quiet", str(remote), str(local)], parent)
    if write_receipt_file:
        write_test_receipt(
            local, sequence, request,
            receipt_source if receipt_source is not None else source_commit,
        )
    current_commit = None
    if publish_current:
        cur_body = current_body if current_body is not None else source_body
        if current_status is None:
            current_status = {
                "request": request, "received": sequence,
                "state": "active", "holds": [],
            }
        current_commit = commit_remote_state(remote, cur_body, current_status)
    return {
        "remote": remote, "local": local, "source": source_commit,
        "body": source_body, "current": current_commit,
    }


@unittest.skipUnless(GIT is not None, "git unavailable")
class ReceiptClearanceTests(unittest.TestCase):
    def test_real_ack_receipt_runs_synthetic_closed_loop(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(
                folder, write_receipt_file=False, publish_current=False
            )
            # Generate the receipt through the real generic acknowledge path
            # in the temporary clone only.
            with mock.patch.object(
                preflight._mailbox, "ROOT", fixture["local"]
            ), contextlib.redirect_stdout(io.StringIO()):
                tip, status, _body = preflight._mailbox.inspect("T-1")
                self.assertEqual(tip, fixture["source"])
                self.assertEqual(status["received"], 0)
                self.assertEqual(
                    preflight._mailbox.acknowledge("T-1", tip), 0
                )
            # Simulate the post-ack active snapshot on the temporary remote.
            commit_remote_state(
                fixture["remote"], fixture["body"],
                {"request": "T-1", "received": 1, "state": "active", "holds": []},
            )
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                result = preflight.receipt_clearance_check(
                    fixture["local"], "T-1", 1
                )
            self.assertIs(type(result), bool)
            self.assertIs(result, False)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")

            attempts = Path(folder) / "attempts"
            attempts.mkdir()
            candidate = object()
            summary = {
                "ok": True, "status": "ok", "full_bytes": 42271,
                "full_sha256": preflight.FULL_SHA256, "blocks": [],
            }
            endpoint_records = []

            def endpoint(content, attempt_id):
                endpoint_records.append((content, attempt_id))

            factory = mock.Mock(return_value="c" * 32)
            stop_check = preflight.make_receipt_mailbox_stop_check(
                fixture["local"], "T-1", 1
            )
            with mock.patch.object(
                preflight, "_load_verified_candidate",
                return_value=(candidate, summary),
            ):
                flow = preflight.run_parent_preflight(
                    ROOT, attempts, endpoint,
                    stop_check=stop_check, attempt_id_factory=factory,
                )
            self.assertEqual(flow["status"], "preflight_endpoint_reached")
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(endpoint_records, [(candidate, "c" * 32)])
            saved = json.loads((attempts / ("c" * 32 + ".json")).read_bytes())
            self.assertEqual(saved["attempt_id"], "c" * 32)
            self.assertNotIn(str(fixture["local"]), json.dumps(flow))
            self.assertNotIn(fixture["body"], json.dumps(flow))

    def test_receipt_requires_exact_format_and_existing_ancestor_source(self):
        base_cases = [
            ("missing_receipt", {"write_receipt_file": False}),
            ("wrong_request_content", {"receipt_raw": b"OTHER {src}\n"}),
            ("no_trailing_newline", {"receipt_raw": b"T-1 {src}"}),
            ("extra_line", {"receipt_raw": b"T-1 {src}\nextra\n"}),
            ("two_spaces", {"receipt_raw": b"T-1  {src}\n"}),
            ("invalid_hex", {"receipt_source": "not-a-commit"}),
            ("missing_source_object", {"receipt_source": "0" * 40}),
            ("missing_source_with_valid_hex", {"receipt_source": "f" * 40}),
        ]
        for name, options in base_cases:
            with self.subTest(case=name), \
                    tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
                receipt_raw = options.pop("receipt_raw", None)
                fixture = make_receipt_fixture(folder, **options)
                if receipt_raw is not None:
                    write_test_receipt(
                        fixture["local"], 1, "T-1", fixture["source"],
                        raw=receipt_raw.replace(b"{src}", fixture["source"].encode()),
                    )
                self.assertIs(
                    preflight.receipt_clearance_check(
                        fixture["local"], "T-1", 1
                    ),
                    True,
                )
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(folder)
            tree = git_run(["rev-parse", "HEAD^{tree}"], fixture["local"]).stdout.strip()
            dangling = git_run([
                "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit-tree", tree, "-m", "unrelated",
            ], fixture["local"]).stdout.strip()
            write_test_receipt(fixture["local"], 1, "T-1", dangling)
            self.assertIs(
                preflight.receipt_clearance_check(fixture["local"], "T-1", 1),
                True,
            )
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(
                folder, sequence=2, request="T-1",
                source_status={"request": "T-1", "received": 0,
                               "state": "waiting", "holds": []},
            )
            self.assertIs(
                preflight.receipt_clearance_check(fixture["local"], "T-1", 2),
                True,
            )
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(
                folder, sequence=2, request="T-1",
                body="# 1 T-1\nwrong header\n",
                source_status={"request": "T-1", "received": 1,
                               "state": "waiting", "holds": []},
            )
            self.assertIs(
                preflight.receipt_clearance_check(fixture["local"], "T-1", 2),
                True,
            )
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(
                folder, sequence=1, request="T-1",
                source_status={"request": "T-1", "received": 0,
                               "state": "done", "holds": []},
            )
            self.assertIs(
                preflight.receipt_clearance_check(fixture["local"], "T-1", 1),
                True,
            )
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(
                folder, sequence=1, request="T-1",
                source_status_raw=(
                    b'{"request":"T-1","received":0,"received":0,'
                    b'"state":"waiting","holds":[]}\n'
                ),
            )
            self.assertIs(
                preflight.receipt_clearance_check(fixture["local"], "T-1", 1),
                True,
            )

    def test_receipt_rejects_post_claim_changes_and_paused_integration(self):
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(folder)
            self.assertIs(
                preflight.receipt_clearance_check(
                    fixture["local"], "T-1", 1
                ),
                False,
            )
            # Unrelated new commit on remote main keeps source ancestor and clear.
            commit_remote_state(
                fixture["remote"], fixture["body"],
                {"request": "T-1", "received": 1,
                 "state": "active", "holds": []},
                extra_files={"notes.txt": b"unrelated\n"},
            )
            self.assertIs(
                preflight.receipt_clearance_check(
                    fixture["local"], "T-1", 1
                ),
                False,
            )
            # Same-sequence instruction body changed after claim: stop.
            commit_remote_state(
                fixture["remote"], "# 1 T-1\nchanged after claim\n",
                {"request": "T-1", "received": 1,
                 "state": "active", "holds": []},
            )
            self.assertIs(
                preflight.receipt_clearance_check(
                    fixture["local"], "T-1", 1
                ),
                True,
            )
        for name, options in (
            ("stop", {"stop": True}),
            ("hold", {"status": {"request": "T-1", "received": 1,
                                 "state": "active", "holds": ["R-004-40"]}}),
            ("non_active", {"status": {"request": "T-1", "received": 1,
                                       "state": "received", "holds": []}}),
            ("duplicate_keys", {"raw_status": (
                b'{"request":"T-1","received":1,"state":"active",'
                b'"state":"active","holds":[]}\n')}),
            ("nan_number", {"raw_status": (
                b'{"request":"T-1","received":1,"state":"active",'
                b'"holds":[],"checkpoint":NaN}\n')}),
        ):
            with self.subTest(case=name), \
                    tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
                fixture = make_receipt_fixture(folder, publish_current=False)
                if name in ("stop", "hold"):
                    status = options.get("status", {
                        "request": "T-1", "received": 1,
                        "state": "active", "holds": [],
                    })
                    commit_remote_state(
                        fixture["remote"], fixture["body"], status,
                        stop=options.get("stop", False),
                    )
                else:
                    commit_remote_state(
                        fixture["remote"], fixture["body"],
                        raw_status=options.get("status") and
                        (json.dumps(options["status"]) + "\n").encode()
                        or options.get("raw_status"),
                    )
                self.assertIs(
                    preflight.receipt_clearance_check(
                        fixture["local"], "T-1", 1
                    ),
                    True,
                )

        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(folder)
            attempts = Path(folder) / "attempts"
            attempts.mkdir()
            missing = Path(folder) / "missing_origin"
            git_run(["remote", "set-url", "origin", str(missing)], fixture["local"])
            candidate = object()
            summary = {
                "ok": True, "status": "ok", "full_bytes": 42271,
                "full_sha256": preflight.FULL_SHA256, "blocks": [],
            }
            endpoint = mock.Mock()
            factory = mock.Mock(return_value="d" * 32)
            stop_check = preflight.make_receipt_mailbox_stop_check(
                fixture["local"], "T-1", 1
            )
            with mock.patch.object(
                preflight, "_load_verified_candidate",
                return_value=(candidate, summary),
            ):
                flow = preflight.run_parent_preflight(
                    ROOT, attempts, endpoint,
                    stop_check=stop_check, attempt_id_factory=factory,
                )
            self.assertEqual(flow, {"ok": False, "status": "stopped"})
            self.assertEqual(factory.call_count, 1)
            endpoint.assert_not_called()
            saved = json.loads((attempts / ("d" * 32 + ".json")).read_bytes())
            self.assertEqual(saved["attempt_id"], "d" * 32)
        with tempfile.TemporaryDirectory(prefix="pp_mb_") as folder:
            fixture = make_receipt_fixture(folder)
            with mock.patch.object(
                preflight._mailbox, "git",
                side_effect=subprocess.TimeoutExpired("git", 20),
            ):
                self.assertIs(
                    preflight.receipt_clearance_check(
                        fixture["local"], "T-1", 1
                    ),
                    True,
                )


if __name__ == "__main__":
    unittest.main()
