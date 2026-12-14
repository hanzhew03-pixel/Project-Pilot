import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import mailbox as box


class MailboxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote = Path(tmp.name) / "remote"
        self.client = Path(tmp.name) / "local"
        self.run_git("init", "-q", "-b", "main", str(self.remote), cwd=tmp.name)
        (self.remote / box.BOX).mkdir()
        (self.remote / box.OUTBOX).write_text("feedback\n")
        self.publish()
        self.run_git("clone", "-q", str(self.remote), str(self.client), cwd=tmp.name)
        override = patch.object(box, "ROOT", self.client)
        override.start()
        self.addCleanup(override.stop)

    def run_git(self, *args, cwd=None):
        subprocess.run(["git", "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", *args],
                       cwd=cwd or self.remote, check=True, capture_output=True)

    def publish(self, body="# 1 T-1\nread only", received=0, request="T-1"):
        (self.remote / box.STATUS).write_text(json.dumps(
            dict(request=request, received=received, state="waiting")))
        (self.remote / box.INBOX).write_text(body)
        self.run_git("add", "communication")
        self.run_git("commit", "-qm", "message")

    def test_receipt_and_duplicate(self):
        tip, _, _ = box.inspect("T-1")
        self.assertEqual(box.acknowledge("T-1", tip), 0)
        self.assertEqual(json.loads((self.client / box.STATUS).read_text())["received"], 1)
        self.assertIn(tip, (self.client / box.OUTBOX).read_text(encoding="utf-8"))
        with self.assertRaises(box.Stop):
            box.acknowledge("T-1", tip)
        self.run_git("restore", "--", box.BOX, cwd=self.client)
        with self.assertRaises(FileExistsError):
            box.acknowledge("T-1", tip)

    def test_new_remote_without_touching_worktree(self):
        self.publish("# 2 T-2\nsecond", 1, "T-2")
        self.assertIn("second", box.inspect("T-2")[2])
        self.assertNotIn("second", (self.client / box.INBOX).read_text())
        with self.assertRaises(box.Stop):
            box.inspect("T-1")

    def test_stale_ack(self):
        tip = box.inspect("T-1")[0]
        self.publish("# 1 T-1\nchanged")
        with self.assertRaises(box.Stop):
            box.acknowledge("T-1", tip)

    def test_invalid_and_replayed_messages(self):
        for body in ["# 3 T-1\ngap", "# 1 T-2\nwrong", "# 1 T-1\n", "bad"]:
            self.publish(body)
            with self.assertRaises(box.Stop):
                box.inspect("T-1")
        self.publish(received=1)
        self.assertIsNone(box.inspect("T-1"))

    @patch("tools.mailbox.inspect", return_value=None)
    def test_schedule(self, inspect):
        clock = [0]
        with patch.object(box.time, "monotonic", lambda: clock[-1]), \
             patch.object(box.time, "sleep", lambda delay: clock.append(clock[-1]+delay)):
            self.assertEqual(box.poll("T-1"), 1)
        self.assertEqual(clock[1:], list(range(300, 1800, 120)))
        self.assertEqual(inspect.call_count, 13)

    @patch("tools.mailbox.time.sleep")
    @patch("tools.mailbox.inspect")
    def test_recovers_after_network_timeout(self, inspect, sleep):
        inspect.side_effect = [subprocess.TimeoutExpired("git", 20), ("abc", {}, "ok")]
        self.assertEqual(box.poll("T-1"), 0)
        self.assertEqual(inspect.call_count, 2)
