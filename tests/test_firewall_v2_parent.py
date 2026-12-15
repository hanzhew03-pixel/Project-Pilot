"""Local simulations for the v2 parent."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.test_firewall_v2_preflight import (
    commit_remote_state, git_run, make_receipt_fixture,
)
from tools import firewall_v2_parent as parent
from tools import firewall_v2_preflight as pre

ROOT = Path(__file__).resolve().parents[1]
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAIN_SHA256 = "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5"


def _machine_receipt_fixture(folder, *, real_ack=False, stop=False):
    raw = git_run(
        ["cat-file", "blob", f"{pre.LOCKED_COMMIT}:{pre.CANDIDATE_PATH}"],
        ROOT, binary=True,
    ).stdout
    fixture = make_receipt_fixture(
        folder, request="T-1", sequence=1,
        write_receipt_file=not real_ack, publish_current=False,
        source_files={pre.CANDIDATE_PATH: raw},
    )
    local = fixture["local"]
    if real_ack:
        with patch.object(pre._mailbox, "ROOT", local), \
                contextlib.redirect_stdout(io.StringIO()):
            tip, _status, _body = pre._mailbox.inspect("T-1")
            if tip != fixture["source"]:
                raise AssertionError("ack source mismatch")
            if pre._mailbox.acknowledge("T-1", tip) != 0:
                raise AssertionError("ack failed")
    commit_remote_state(
        fixture["remote"], fixture["body"],
        {"request": "T-1", "received": 1, "state": "active", "holds": []},
        stop=stop,
    )
    (local / ".pilot-local" / "firewall-attempts").mkdir(
        parents=True, exist_ok=True
    )
    return fixture


def _prepare_process_worker(config_path):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    from tools import firewall_v2_parent as parent_mod
    from tools import firewall_v2_preflight as pre_mod
    pre_mod.LOCKED_COMMIT = config["locked_commit"]
    marker = Path(config["marker_dir"]) / (
        "endpoint-" + str(config["worker"]) + ".txt"
    )

    def endpoint(block, token):
        marker.write_text("called", encoding="utf-8")
        return True

    result = parent_mod.prepare_once(
        config["repo"], config["request"], config["sequence"], endpoint
    )
    Path(config["result"]).write_text(
        json.dumps(result, sort_keys=True), encoding="utf-8"
    )


class ParentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="中文 O'Brien ")
        self.addCleanup(temp.cleanup)
        self.fixture = make_receipt_fixture(temp.name)
        self.repo = self.fixture["local"]
        self.attempts = self.repo / ".pilot-local" / "firewall-attempts"
        self.attempts.mkdir()
        raw = (Path(__file__).resolve().parents[1] / pre.CANDIDATE_PATH).read_bytes()
        # Windows worktrees may check out CRLF. Verify the canonical fixture.
        raw = raw.replace(b"\r\n", b"\n")
        reader = patch.object(pre, "_read_locked_blob", return_value=raw)
        self.read = reader.start()
        self.addCleanup(reader.stop)

    def prepare(self, endpoint):
        return parent.prepare_once(self.repo, "T-1", 1, endpoint)

    def test_concurrent_claims_are_exclusive(self):
        endpoint = Mock(return_value=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.prepare, [endpoint, endpoint]))
        self.assertCountEqual([r["status"] for r in results],
                              ["offline_review_complete", "sequence_reserved"])
        endpoint.assert_called_once()
        block, token = endpoint.call_args.args
        self.assertEqual(block.sha256, pre.BLOCK_SPECS[1]["sha256"])
        for name in ("instruction-1", token):
            saved = json.loads((self.attempts / (name + ".json")).read_bytes())
            self.assertEqual(saved["attempt_id"], token)
        self.assertNotIn(token, json.dumps(results))

    def test_stop_keeps_reservation(self):
        commit_remote_state(self.fixture["remote"], self.fixture["body"],
                            {"request": "T-1", "received": 1, "state": "active",
                             "holds": []}, stop=True)
        endpoint = Mock()
        self.assertEqual(self.prepare(endpoint)["status"], "stopped")
        self.assertEqual(self.prepare(endpoint)["status"], "sequence_reserved")
        endpoint.assert_not_called()

    def test_bad_blob_never_registers(self):
        self.read.return_value = b"invalid"
        self.assertEqual(self.prepare(None)["status"], "invalid_input")
        self.assertEqual(self.prepare(Mock())["status"], "hash_mismatch")
        self.assertFalse(list(self.attempts.iterdir()))

    def test_incomplete_endpoint_cannot_retry(self):
        endpoint = Mock(return_value=None)
        self.assertEqual(self.prepare(endpoint)["status"], "endpoint_failed")
        self.read.assert_called_once()
        self.assertEqual(self.prepare(endpoint)["status"], "sequence_reserved")
        endpoint.assert_called_once()

    def test_sync_failure_leaves_claim(self):
        endpoint = Mock()
        with patch.object(parent.os, "fsync", side_effect=OSError):
            self.assertEqual(self.prepare(endpoint)["status"], "reservation_failed")
        self.assertEqual(self.prepare(endpoint)["status"], "sequence_reserved")
        endpoint.assert_not_called()


class ParentRealGitTests(unittest.TestCase):
    def test_real_ack_chinese_repository_reads_locked_object_once(self):
        with tempfile.TemporaryDirectory(prefix="中文 O'Brien ") as folder:
            fixture = _machine_receipt_fixture(
                folder, real_ack=True, stop=False
            )
            local = fixture["local"]
            attempts = local / ".pilot-local" / "firewall-attempts"
            endpoint_calls = []

            def endpoint(block, token):
                endpoint_calls.append((block, token))
                return True

            real_read = pre._read_locked_blob
            read_calls = []

            def counted_read(repo_dir):
                read_calls.append(1)
                return real_read(repo_dir)

            out, err = io.StringIO(), io.StringIO()
            with patch.object(pre, "LOCKED_COMMIT", fixture["source"]), \
                    patch.object(pre, "_read_locked_blob",
                                 side_effect=counted_read), \
                    contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(err):
                result = parent.prepare_once(local, "T-1", 1, endpoint)
            self.assertEqual(result, {
                "ok": True, "status": "offline_review_complete",
                "main_sha256": MAIN_SHA256,
            })
            self.assertEqual(len(read_calls), 1)
            self.assertEqual(len(endpoint_calls), 1)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")
            block, token = endpoint_calls[0]
            self.assertEqual(block.index, 2)
            self.assertEqual(block.name, "main")
            self.assertEqual(block.sha256, MAIN_SHA256)
            self.assertEqual(
                hashlib.sha256(block.text.encode("utf-8")).hexdigest(),
                MAIN_SHA256,
            )
            self.assertNotIn(token, json.dumps(result))
            self.assertNotIn(str(local), json.dumps(result))
            files = {path.name: path.read_bytes() for path in attempts.iterdir()}
            self.assertEqual(set(files), {"instruction-1.json", token + ".json"})
            instruction = json.loads(files["instruction-1.json"])
            attempt = json.loads(files[token + ".json"])
            self.assertEqual(instruction["attempt_id"], token)
            self.assertEqual(attempt["attempt_id"], token)
            self.assertEqual(instruction["locked_commit"], fixture["source"])
            self.assertEqual(attempt["locked_commit"], fixture["source"])

    def test_pause_after_reservation_keeps_attempt_and_no_reopen(self):
        with tempfile.TemporaryDirectory(prefix="中文 O'Brien ") as folder:
            fixture = _machine_receipt_fixture(
                folder, real_ack=True, stop=True
            )
            local = fixture["local"]
            attempts = local / ".pilot-local" / "firewall-attempts"
            endpoint = Mock()
            with patch.object(pre, "LOCKED_COMMIT", fixture["source"]):
                first = parent.prepare_once(local, "T-1", 1, endpoint)
                self.assertEqual(first, {"ok": False, "status": "stopped"})
                endpoint.assert_not_called()
                files_before = {
                    path.name: path.read_bytes() for path in attempts.iterdir()
                }
                self.assertEqual(len(files_before), 2)
                self.assertIn("instruction-1.json", files_before)
                instruction = json.loads(files_before["instruction-1.json"])
                token = instruction["attempt_id"]
                self.assertIn(token + ".json", files_before)
                second = parent.prepare_once(local, "T-1", 1, endpoint)
                self.assertEqual(second, {"ok": False, "status": "sequence_reserved"})
                endpoint.assert_not_called()
                files_after = {
                    path.name: path.read_bytes() for path in attempts.iterdir()
                }
                self.assertEqual(files_after, files_before)

    def test_two_independent_processes_share_sequence_reservation(self):
        with tempfile.TemporaryDirectory(prefix="pp_parent_procs_") as folder:
            fixture = _machine_receipt_fixture(
                folder, real_ack=False, stop=False
            )
            local = fixture["local"]
            attempts = local / ".pilot-local" / "firewall-attempts"
            work = Path(folder) / "work"
            markers = work / "markers"
            results_dir = work / "results"
            markers.mkdir(parents=True)
            results_dir.mkdir(parents=True)
            processes = []
            for worker in range(2):
                config = {
                    "repo": str(local), "request": "T-1", "sequence": 1,
                    "locked_commit": fixture["source"],
                    "marker_dir": str(markers), "worker": worker,
                    "result": str(results_dir / f"result-{worker}.json"),
                }
                config_path = work / f"config-{worker}.json"
                config_path.write_text(
                    json.dumps(config), encoding="utf-8"
                )
                code = (
                    "import sys; from tests.test_firewall_v2_parent import "
                    "_prepare_process_worker; "
                    "_prepare_process_worker(sys.argv[1])"
                )
                processes.append(subprocess.Popen(
                    [sys.executable, "-c", code, str(config_path)],
                    cwd=str(ROOT), stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=True, encoding="utf-8",
                    errors="replace", creationflags=CREATE_NO_WINDOW,
                ))
            for process in processes:
                stdout, stderr = process.communicate(timeout=80)
                self.assertEqual(process.returncode, 0, stderr)
                self.assertEqual(stdout, "")
                self.assertEqual(stderr, "")
            outcomes = [
                json.loads((results_dir / f"result-{i}.json").read_text(
                    encoding="utf-8"))
                for i in range(2)
            ]
            self.assertCountEqual(
                [item["status"] for item in outcomes],
                ["offline_review_complete", "sequence_reserved"],
            )
            complete = next(
                item for item in outcomes
                if item["status"] == "offline_review_complete"
            )
            reserved = next(
                item for item in outcomes
                if item["status"] == "sequence_reserved"
            )
            self.assertEqual(complete, {
                "ok": True, "status": "offline_review_complete",
                "main_sha256": MAIN_SHA256,
            })
            self.assertEqual(reserved, {
                "ok": False, "status": "sequence_reserved",
            })
            self.assertEqual(len(list(markers.iterdir())), 1)
            files = {
                path.name: path.read_bytes() for path in attempts.iterdir()
            }
            self.assertEqual(len(files), 2)
            self.assertIn("instruction-1.json", files)
            instruction = json.loads(files["instruction-1.json"])
            token = instruction["attempt_id"]
            self.assertIn(token + ".json", files)
            attempt = json.loads(files[token + ".json"])
            self.assertEqual(attempt["attempt_id"], token)
            self.assertNotIn(token, json.dumps(outcomes))
            self.assertNotIn(str(local), json.dumps(outcomes))
