"""Unit tests for local Northstar mutual-exclusion lock (tools/northstar_lock.py)."""
import tempfile
import unittest
from pathlib import Path

from tools.northstar_lock import (
    NorthstarLockError,
    acquire_lock,
    lock_status,
    release_lock,
)


class NorthstarLockTests(unittest.TestCase):
    def test_acquire_blocks_second_owner_and_allows_owner_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            lp = Path(tmp) / "ns.lock.json"
            clock = [1000.0]
            no_procs = lambda: []
            now = lambda: clock[0]

            st0 = lock_status(lock_path=lp, process_lister=no_procs, now_fn=now)
            self.assertFalse(st0["busy"])

            acq = acquire_lock("antigravity", "precheck", ttl_s=300, lock_path=lp, process_lister=no_procs, now_fn=now)
            self.assertEqual(acq["owner"], "antigravity")
            self.assertTrue(lock_status(lock_path=lp, process_lister=no_procs, now_fn=now)["busy"])

            # Second agent is blocked while TTL active
            with self.assertRaises(NorthstarLockError):
                acquire_lock("codex", "capture", ttl_s=300, lock_path=lp, process_lister=no_procs, now_fn=now)
            # Second agent cannot release first agent's lock
            with self.assertRaises(NorthstarLockError):
                release_lock("codex", lock_path=lp, process_lister=no_procs)

            # Owner cannot release while a game process is still running
            with self.assertRaises(NorthstarLockError):
                release_lock("antigravity", lock_path=lp, process_lister=lambda: ["Titanfall2.exe"])

            rel = release_lock("antigravity", lock_path=lp, process_lister=no_procs)
            self.assertTrue(rel["released"])
            self.assertFalse(lock_status(lock_path=lp, process_lister=no_procs, now_fn=now)["busy"])

    def test_running_process_blocks_acquire_and_expired_lock_clears(self):
        with tempfile.TemporaryDirectory() as tmp:
            lp = Path(tmp) / "ns.lock.json"
            clock = [2000.0]
            now = lambda: clock[0]

            with self.assertRaises(NorthstarLockError):
                acquire_lock(
                    "antigravity", "test", ttl_s=60, lock_path=lp,
                    process_lister=lambda: ["NorthstarLauncher.exe"], now_fn=now,
                )

            acquire_lock("antigravity", "first", ttl_s=60, lock_path=lp, process_lister=lambda: [], now_fn=now)
            # Advance past TTL -> second owner can cleanly take over when no processes run
            clock[0] = 2065.0
            acq2 = acquire_lock("codex", "second", ttl_s=120, lock_path=lp, process_lister=lambda: [], now_fn=now)
            self.assertEqual(acq2["owner"], "codex")


if __name__ == "__main__":
    unittest.main()
