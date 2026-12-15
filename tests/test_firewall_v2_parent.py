"""Local simulations for the v2 parent."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.test_firewall_v2_preflight import make_receipt_fixture, commit_remote_state
from tools import firewall_v2_parent as parent
from tools import firewall_v2_preflight as pre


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
