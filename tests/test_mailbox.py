import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import mailbox as box

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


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
                       cwd=cwd or self.remote, check=True, capture_output=True,
                       creationflags=CREATE_NO_WINDOW)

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
        self.assertEqual(clock[1:], list(range(120, 1801, 120)))
        self.assertEqual(inspect.call_count, 15)

    def test_reply_stops_wait_even_at_last_check(self):
        for attempt in (1, 2, 3, 15):
            with self.subTest(attempt=attempt):
                clock = [0.0]
                checks = []

                def inspect(request, cache):
                    checks.append(clock[0])
                    clock[0] += 7.5  # Git 耗时不应累积到下个检查点
                    if len(checks) == attempt:
                        return "abc", {}, "reply"

                def sleep(delay):
                    clock[0] += delay + 0.05

                with patch.object(box.time, "monotonic", lambda: clock[0]), patch.object(
                    box.time, "sleep", sleep
                ), patch.object(box, "inspect", inspect):
                    self.assertEqual(box.poll("T-1"), 0)
                self.assertEqual(len(checks), attempt)
                for index, timestamp in enumerate(checks, 1):
                    self.assertAlmostEqual(timestamp, index * 120 + 0.05)

    @patch("tools.mailbox.time.sleep")
    @patch("tools.mailbox.inspect", return_value=None)
    def test_check_without_wait(self, inspect, sleep):
        self.assertEqual(box.poll("T-1", once=True), 1)
        sleep.assert_called_once_with(0)
        inspect.assert_called_once_with("T-1")

    @patch("tools.mailbox.time.sleep")
    @patch("tools.mailbox.inspect")
    def test_recovers_after_network_timeout(self, inspect, sleep):
        inspect.side_effect = [subprocess.TimeoutExpired("git", 20), ("abc", {}, "ok")]
        self.assertEqual(box.poll("T-1"), 0)
        self.assertEqual(inspect.call_count, 2)

    def test_status_first_and_reply_without_status_change(self):
        self.publish("# 1 T-1\nold", received=1)
        cache = {}
        with patch.object(box, "read", wraps=box.read) as read:
            self.assertIsNone(box.inspect("T-1", cache))
            self.assertIsNone(box.inspect("T-1", cache))
            self.publish("# 2 T-1\nnew", received=1)
            self.assertIn("new", box.inspect("T-1", cache)[2])
            self.publish("# 2 T-1\nnew", received=2, request="T-2")
            with self.assertRaises(box.Stop):
                box.inspect("T-1", cache)
            self.assertEqual([call.args[1] for call in read.call_args_list], [
                box.STATUS, box.INBOX, box.STATUS, box.STATUS, box.INBOX, box.STATUS,
            ])

    def activate(self):
        status = dict(request="T-1", received=0, state="active", checkpoint=4,
                      holds=["directory"])
        (self.remote / box.STATUS).write_text(json.dumps(status))
        self.run_git("commit", "-qam", "active")
        self.run_git("pull", "--ff-only", cwd=self.client)

    def test_active_ack_preserves_progress_and_holds(self):
        self.activate()
        tip = box.inspect("T-1")[0]
        box.acknowledge("T-1", tip)
        status = json.loads((self.client / box.STATUS).read_text())
        self.assertEqual(status, dict(request="T-1", received=1, state="active",
                                      checkpoint=4, holds=["directory"]))

    def test_stop_preempts_pending_and_cached(self):
        self.activate()
        tip = box.inspect("T-1")[0]
        (self.remote / box.BOX / "STOP.md").write_text("stop")
        self.run_git("add", "communication")
        self.run_git("commit", "-qm", "halt")
        with self.assertRaisesRegex(box.Stop, "STOP.md"):
            box.acknowledge("T-1", tip)
        self.assertFalse((self.client / ".pilot-local").exists())

    def test_active_does_not_wait(self):
        self.activate()
        with patch("sys.argv", ["mailbox", "wait", "T-1"]), patch.object(box, "poll") as poll:
            self.assertEqual(box.main(), 2)
            poll.assert_not_called()
