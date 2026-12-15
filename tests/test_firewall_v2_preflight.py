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
        finally:
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
