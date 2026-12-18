import json
import threading
import time
import unittest

from tools.live_input_adapter import (
    LiveInputAdapter,
    VK_D,
    VK_SPACE,
    VK_W,
)
from tools.movement_probe import NEUTRAL, probe


class FakeBackend:
    def __init__(self, foreground=123):
        self.foreground = foreground
        self.sent = []
        self.fail = set()

    def send_key(self, vk, down):
        if (vk, down) in self.fail:
            return False
        self.sent.append((vk, down))
        return True

    def get_foreground(self):
        return self.foreground


def wait_until(predicate, timeout=1.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def probe_samples(n=121):
    for i in range(n):
        yield json.dumps(dict(
            version=1, session="demo", source="server", map="mp_angel_city",
            seq=i, time_s=i / 20, position=[max(0, min(i - 20, 10)), 0, 0],
            velocity=[0, 0, 10 if i == 61 else 0],
            grounded=not 61 <= i < 70, wall_running=None, jump_pressed=None,
            forward=int(20 < i <= 30), right=0,
        ))


class AdapterTests(unittest.TestCase):
    def test_failed_release_retains_pending_key_and_closes_adapter(self):
        for mode in ("false", "exception"):
            events = []

            def send(key, down):
                events.append((key, down))
                if len(events) == 2:
                    if mode == "exception":
                        raise OSError
                    return False
                return True

            adapter = LiveInputAdapter(123, send_key=send,
                                       get_foreground=lambda: 123, watchdog=False)
            self.assertTrue(adapter.apply(0, (1, 0, False)))
            self.assertFalse(adapter.release())
            self.assertEqual(adapter.held_keys, {VK_W})
            self.assertEqual(adapter.abort_reason, "release_failed")
            self.assertTrue(adapter.release())
            self.assertFalse(adapter.held_keys)
            self.assertFalse(adapter.apply(1, (1, 0, False)))
            self.assertEqual(events, [(VK_W, True), (VK_W, False), (VK_W, False)])

    def test_absolute_changes_and_single_jump_tap(self):
        backend = FakeBackend()
        actions = []
        clock = [0.0]
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground, clock=lambda: clock[0],
            watchdog=False, on_action=actions.append,
        )
        self.assertTrue(adapter.apply(0, (0, 0, False)))
        self.assertEqual(backend.sent, [])
        self.assertTrue(adapter.apply(1, (1, 0, False)))
        self.assertTrue(adapter.apply(2, (1, 0, False)))
        self.assertEqual(backend.sent, [(VK_W, True)])
        self.assertTrue(adapter.apply(3, (1, 1, False)))
        self.assertTrue(adapter.apply(4, (0, 0, True)))
        self.assertTrue(adapter.apply(5, (0, 0, True)))
        self.assertTrue(adapter.apply(6, (0, 0, False)))
        self.assertTrue(adapter.apply(7, (0, 0, True)))
        self.assertEqual(backend.sent, [
            (VK_W, True), (VK_D, True), (VK_D, False), (VK_W, False),
            (VK_SPACE, True), (VK_SPACE, False),
            (VK_SPACE, True), (VK_SPACE, False),
        ])
        self.assertEqual([a["seq"] for a in actions], [1, 3, 4, 7])
        self.assertEqual(adapter.held_keys, frozenset())
        before = list(backend.sent)
        adapter.release()
        adapter.release()
        self.assertEqual(backend.sent, before)
        self.assertFalse(adapter.aborted)
        self.assertFalse(adapter.note_feedback())
        self.assertFalse(adapter.apply(8, (1, 0, False)))

    def test_invalid_state_and_send_failure_release(self):
        backend = FakeBackend()
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground, watchdog=False,
        )
        self.assertFalse(adapter.apply(-1, (0, 0, False)))
        self.assertFalse(adapter.apply(0, (2, 0, False)))
        self.assertFalse(adapter.apply(0, (0, 0, 1)))
        self.assertEqual(backend.sent, [])

        backend.fail.add((VK_W, True))
        self.assertFalse(adapter.apply(1, (1, 0, False)))
        self.assertEqual(adapter.abort_reason, "send_failed")
        self.assertTrue(adapter.aborted)
        self.assertEqual(adapter.held_keys, frozenset())

        backend2 = FakeBackend()
        backend2.fail.add((VK_D, True))
        adapter2 = LiveInputAdapter(
            123, send_key=backend2.send_key,
            get_foreground=backend2.get_foreground, watchdog=False,
        )
        self.assertTrue(adapter2.apply(1, (1, 0, False)))
        self.assertFalse(adapter2.apply(2, (1, 1, False)))
        self.assertEqual(adapter2.abort_reason, "send_failed")
        self.assertIn((VK_W, False), backend2.sent)
        self.assertEqual(adapter2.held_keys, frozenset())

    def test_focus_loss_releases_and_never_sets_focus(self):
        backend = FakeBackend()
        actions = []
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground,
            watchdog=False, on_action=actions.append,
        )
        self.assertTrue(adapter.apply(1, (1, 0, False)))
        self.assertEqual(adapter.held_keys, frozenset({VK_W}))
        backend.foreground = 999
        self.assertFalse(adapter.apply(2, (1, 0, False)))
        self.assertEqual(adapter.abort_reason, "focus_lost")
        self.assertTrue(adapter.aborted)
        self.assertEqual(adapter.held_keys, frozenset())
        self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])
        adapter.release()
        adapter.release()
        self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])
        self.assertEqual(len(actions), 1)

    def test_timeout_cannot_be_erased_between_watchdog_polls(self):
        # Freeze the monitor so the caller wins the lock after the deadline.
        for caller in ("feedback", "action", "release"):
            with self.subTest(caller=caller):
                backend = FakeBackend()
                now = [0.0]
                adapter = LiveInputAdapter(
                    123, send_key=backend.send_key, get_foreground=backend.get_foreground,
                    clock=lambda: now[0], watchdog=False)
                self.assertTrue(adapter.note_feedback())
                self.assertTrue(adapter.apply(0, (1, 0, False)))
                now[0] = 0.260
                if caller == "feedback":
                    self.assertFalse(adapter.note_feedback())
                elif caller == "action":
                    self.assertFalse(adapter.apply(1, (1, 1, False)))
                else:
                    # A successful release confirms cleanup only.
                    self.assertTrue(adapter.release())
                self.assertTrue(adapter.aborted)
                self.assertEqual(adapter.abort_reason, "feedback_timeout")
                self.assertFalse(adapter.note_feedback())
                self.assertFalse(adapter.apply(2, (1, 0, False)))
                self.assertTrue(adapter.release())
                self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])

    def test_actions_do_not_extend_feedback_deadline(self):
        backend = FakeBackend()
        now = [0.0]
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key, get_foreground=backend.get_foreground,
            clock=lambda: now[0], watchdog=False)
        self.assertTrue(adapter.apply(0, (0, 0, False)))
        now[0] = 0.250
        self.assertTrue(adapter.note_feedback())  # exactly 250 ms is allowed
        now[0] = 0.450
        self.assertTrue(adapter.apply(1, (0, 0, False)))
        now[0] = 0.501
        self.assertFalse(adapter.note_feedback())
        self.assertEqual(adapter.abort_reason, "feedback_timeout")
        self.assertEqual(backend.sent, [])
        adapter.release()

    def test_timeout_during_backend_call_prevents_next_key_down(self):
        now = [0.0]
        backend = FakeBackend()

        def slow_send(vk, down):
            now[0] += 0.3
            return backend.send_key(vk, down)

        adapter = LiveInputAdapter(
            123, send_key=slow_send, get_foreground=backend.get_foreground,
            clock=lambda: now[0], watchdog=False)
        self.assertTrue(adapter.note_feedback())
        self.assertFalse(adapter.apply(0, (1, 1, False)))
        self.assertEqual(adapter.abort_reason, "feedback_timeout")
        self.assertEqual(len(backend.sent), 2)
        self.assertTrue(backend.sent[0][1])
        self.assertEqual(backend.sent[1], (backend.sent[0][0], False))
        self.assertFalse(adapter.held_keys)
        adapter.release()

    def test_expired_action_callback_releases_and_blocks_later_feedback(self):
        backend = FakeBackend()
        now = [0.0]

        def delayed_record(_):
            now[0] += 0.260

        adapter = LiveInputAdapter(
            123, send_key=backend.send_key, get_foreground=backend.get_foreground,
            clock=lambda: now[0], watchdog=False, on_action=delayed_record)
        self.assertFalse(adapter.apply(0, (1, 0, False)))
        self.assertEqual(adapter.abort_reason, "feedback_timeout")
        self.assertFalse(adapter.note_feedback())
        self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])
        self.assertTrue(adapter.release())

    def test_timeout_keeps_failed_release_pending(self):
        backend = FakeBackend()
        now = [0.0]
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key, get_foreground=backend.get_foreground,
            clock=lambda: now[0], watchdog=False)
        self.assertTrue(adapter.apply(0, (1, 0, False)))
        backend.fail.add((VK_W, False))
        now[0] = 0.360
        self.assertFalse(adapter.release())
        self.assertEqual(adapter.held_keys, {VK_W})
        backend.fail.clear()
        self.assertTrue(adapter.release())
        self.assertFalse(adapter.held_keys)
        self.assertEqual(adapter.abort_reason, "feedback_timeout")
        self.assertTrue(adapter.aborted)

    def test_watchdog_feedback_timeout_independent_of_stream(self):
        backend = FakeBackend()
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground,
            feedback_timeout=0.05, poll_interval=0.01,
        )
        blocked = threading.Event()
        feed_started = threading.Event()

        def blocked_stream():
            self.assertTrue(adapter.apply(1, (1, 0, False)))
            feed_started.set()
            # Simulates a stalled reader that never yields another row.
            blocked.wait(0.5)

        thread = threading.Thread(target=blocked_stream, daemon=True)
        thread.start()
        self.assertTrue(feed_started.wait(0.5))
        self.assertTrue(wait_until(lambda: adapter.aborted, 0.5))
        self.assertEqual(adapter.abort_reason, "feedback_timeout")
        self.assertEqual(adapter.held_keys, frozenset())
        self.assertIn((VK_W, False), backend.sent)
        self.assertTrue(blocked.is_set() is False)
        adapter.release()
        before = list(backend.sent)
        adapter.release()
        self.assertEqual(backend.sent, before)
        blocked.set()
        thread.join(timeout=1.0)
        self.assertFalse(thread.is_alive())

    def test_watchdog_kept_alive_by_feedback(self):
        backend = FakeBackend()
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground,
            feedback_timeout=0.08, poll_interval=0.01,
        )
        self.assertTrue(adapter.apply(1, (1, 0, False)))
        for _ in range(8):
            time.sleep(0.02)
            self.assertTrue(adapter.note_feedback())
        self.assertFalse(adapter.aborted)
        self.assertEqual(adapter.held_keys, frozenset({VK_W}))
        adapter.release()
        self.assertEqual(adapter.held_keys, frozenset())
        self.assertIn((VK_W, False), backend.sent)

    def test_watchdog_focus_loss_without_new_rows(self):
        backend = FakeBackend()
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground,
            feedback_timeout=1.0, poll_interval=0.01,
        )
        self.assertTrue(adapter.apply(1, (1, 0, False)))
        backend.foreground = 999
        self.assertTrue(wait_until(lambda: adapter.aborted, 0.5))
        self.assertEqual(adapter.abort_reason, "focus_lost")
        self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])
        adapter.release()
        self.assertEqual(backend.sent, [(VK_W, True), (VK_W, False)])

    def test_probe_integration_records_only_changes(self):
        backend = FakeBackend()
        actions = []
        adapter = LiveInputAdapter(
            123, send_key=backend.send_key,
            get_foreground=backend.get_foreground,
            on_action=actions.append,
        )

        def live_lines():
            for line in probe_samples():
                adapter.note_feedback()
                yield line

        result = probe(live_lines(), adapter.apply, adapter.release)
        self.assertEqual(result, dict(
            samples=121, forward=True, stopped=True, jump_sent=True,
            airborne=True, landed=True,
        ))
        self.assertFalse(adapter.aborted)
        self.assertEqual(adapter.held_keys, frozenset())
        self.assertEqual(backend.sent, [
            (VK_W, True), (VK_W, False),
            (VK_SPACE, True), (VK_SPACE, False),
        ])
        self.assertEqual([a["seq"] for a in actions], [20, 30, 60])
        self.assertEqual(actions[0]["events"], [(VK_W, True)])
        self.assertEqual(actions[2]["events"], [
            (VK_SPACE, True), (VK_SPACE, False),
        ])
        jump_down = actions[2]["event_times"][0]
        jump_up = actions[2]["event_times"][1]
        self.assertEqual((jump_down[0], jump_down[1]), (VK_SPACE, True))
        self.assertEqual((jump_up[0], jump_up[1]), (VK_SPACE, False))
        self.assertGreaterEqual(jump_up[2] - jump_down[2], 0.05)
        before = list(backend.sent)
        adapter.release()
        self.assertEqual(backend.sent, before)


if __name__ == "__main__":
    unittest.main()
