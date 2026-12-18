"""Foreground-only local movement input adapter with independent watchdog.

Safety boundaries:
- Sends only W, D, and Space as ordinary foreground keyboard events.
- Never changes foreground/focus and never sends background messages.
- Aborts and releases held keys on focus loss or >250 ms without feedback.
- release() is unconditional and idempotent; send confirmation is separate
  from observed game movement.
"""
import threading
import time

VK_W = 0x57
VK_D = 0x44
VK_SPACE = 0x20
ALLOWED_KEYS = (VK_W, VK_D, VK_SPACE)


def create_win32_backend():
    """Create standard Windows SendInput / foreground query functions."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    HWND = wintypes.HWND
    user32.GetForegroundWindow.restype = HWND
    user32.GetForegroundWindow.argtypes = []
    user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
    user32.MapVirtualKeyW.restype = wintypes.UINT
    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

    user32.SendInput.argtypes = [
        wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int,
    ]
    user32.SendInput.restype = wintypes.UINT

    def get_foreground():
        return int(user32.GetForegroundWindow() or 0)

    def send_key(vk, down):
        if vk not in ALLOWED_KEYS:
            return False
        event = INPUT()
        event.type = 1
        event.u.ki.wVk = vk & 0xFFFF
        event.u.ki.wScan = int(user32.MapVirtualKeyW(vk, 0)) & 0xFFFF
        event.u.ki.dwFlags = 0 if down else 0x0002
        event.u.ki.time = 0
        event.u.ki.dwExtraInfo = 0
        return int(user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT))) == 1

    return send_key, get_foreground


class LiveInputAdapter:
    def __init__(self, expected_hwnd, *, send_key, get_foreground,
                 clock=time.monotonic, feedback_timeout=0.25,
                 watchdog=True, on_action=None, poll_interval=None,
                 jump_hold_s=0.08):
        if not callable(send_key) or not callable(get_foreground):
            raise TypeError("invalid input backend")
        if not (0 < feedback_timeout <= 1.0):
            raise ValueError("invalid feedback timeout")
        if not (0 <= jump_hold_s <= 0.2):
            raise ValueError("invalid jump hold duration")
        self.expected_hwnd = int(expected_hwnd)
        self._send = send_key
        self._foreground = get_foreground
        self._clock = clock
        self.feedback_timeout = float(feedback_timeout)
        self._jump_hold_s = float(jump_hold_s)
        self._on_action = on_action
        self._lock = threading.RLock()
        self._held = set()
        self._jump_latched = False
        self._active = False
        self._aborted = False
        self._abort_reason = None
        self._last_feedback = None
        self._stop = threading.Event()
        if poll_interval is None:
            poll_interval = min(0.05, self.feedback_timeout / 5.0)
        self._poll_interval = max(0.005, float(poll_interval))
        self._watchdog = None
        if watchdog:
            self._watchdog = threading.Thread(
                target=self._watchdog_loop, name="pp-input-watchdog",
                daemon=True,
            )
            self._watchdog.start()

    @property
    def abort_reason(self):
        with self._lock:
            return self._abort_reason

    @property
    def aborted(self):
        with self._lock:
            return self._aborted

    @property
    def held_keys(self):
        with self._lock:
            return frozenset(self._held)

    def _expired_locked(self, now):
        return self._active and (self._last_feedback is None or
                                 now - self._last_feedback > self.feedback_timeout)

    def _abort_if_expired_locked(self, now):
        if not self._expired_locked(now):
            return False
        self._abort_locked("feedback_timeout")
        return True

    def note_feedback(self):
        """Record an observation row / stream heartbeat while active."""
        with self._lock:
            if self._aborted or self._stop.is_set():
                return False
            # A late heartbeat can acquire the lock before the next watchdog poll.
            now = self._clock()
            if self._abort_if_expired_locked(now):
                return False
            self._active = True
            self._last_feedback = now
            return True

    def apply(self, seq, state):
        """Apply absolute (forward, right, jump) target; return True if confirmed.

        W/D are treated as held absolute targets. A jump target is one press:
        True on a rising edge taps Space down+up once and does not repeat while
        the target remains True. The first action can arm the watchdog, but
        actions do not extend an active deadline. Call note_feedback for new rows.
        """
        if not isinstance(seq, int) or seq < 0:
            return False
        try:
            forward, right, jump = state
        except (TypeError, ValueError):
            return False
        if type(forward) not in (int, float) or type(right) not in (int, float):
            return False
        if forward not in (0, 1) or right not in (0, 1):
            return False
        if type(jump) is not bool:
            return False

        with self._lock:
            if self._aborted or self._stop.is_set():
                return False
            if int(self._foreground() or 0) != self.expected_hwnd:
                self._abort_locked("focus_lost")
                return False
            now = self._clock()
            if self._abort_if_expired_locked(now):
                return False
            # Arm on first use. Only a new observation can extend the deadline.
            if not self._active:
                self._active = True
                self._last_feedback = now

            target = set()
            if forward == 1:
                target.add(VK_W)
            if right == 1:
                target.add(VK_D)

            jump_tap = bool(jump) and not self._jump_latched
            changes = []
            event_times = []

            for vk in sorted(self._held - target):
                sent_at = self._clock()
                if not self._send(vk, False):
                    self._abort_locked("send_failed")
                    return False
                self._held.discard(vk)
                changes.append((vk, False))
                event_times.append((vk, False, sent_at))
            for vk in sorted(target - self._held):
                sent_at = self._clock()
                if self._abort_if_expired_locked(sent_at):
                    return False
                if not self._send(vk, True):
                    self._abort_locked("send_failed")
                    return False
                self._held.add(vk)
                changes.append((vk, True))
                event_times.append((vk, True, sent_at))

            if jump_tap:
                sent_at = self._clock()
                if self._abort_if_expired_locked(sent_at):
                    return False
                if not self._send(VK_SPACE, True):
                    self._abort_locked("send_failed")
                    return False
                self._held.add(VK_SPACE)
                changes.append((VK_SPACE, True))
                event_times.append((VK_SPACE, True, sent_at))
                if self._jump_hold_s > 0:
                    time.sleep(self._jump_hold_s)
                sent_at = self._clock()
                if not self._send(VK_SPACE, False):
                    self._abort_locked("send_failed")
                    return False
                self._held.discard(VK_SPACE)
                changes.append((VK_SPACE, False))
                event_times.append((VK_SPACE, False, sent_at))
                self._jump_latched = True
            elif not jump:
                self._jump_latched = False

            # Backend calls and jump hold run under the same lock as the monitor.
            if self._abort_if_expired_locked(self._clock()):
                return False
            if changes:
                record = {
                    "seq": seq,
                    "monotonic": self._clock(),
                    "forward": int(forward),
                    "right": int(right),
                    "jump": bool(jump),
                    "events": changes,
                    "event_times": event_times,
                    "held": sorted(self._held),
                }
                if self._on_action is not None:
                    self._on_action(record)
                    return not self._abort_if_expired_locked(self._clock())
            return True

    def _release_locked(self):
        for vk in sorted(self._held):
            try:
                if self._send(vk, False):
                    self._held.discard(vk)
            except Exception:
                pass
        if self._held:
            self._aborted = True
            self._abort_reason = self._abort_reason or "release_failed"
        self._jump_latched = False

    def _abort_locked(self, reason):
        if not self._aborted:
            self._aborted = True
            self._abort_reason = reason
        self._active = False
        self._release_locked()

    def release(self):
        """Release keys even on timeout. Check aborted separately for run status."""
        with self._lock:
            self._stop.set()
            try:
                # Closing before the watchdog runs must not hide an expired run.
                if self._active and self._expired_locked(self._clock()):
                    self._aborted = True
                    self._abort_reason = "feedback_timeout"
            finally:
                self._active = False
                self._release_locked()
            return not self._held

    def _watchdog_loop(self):
        while not self._stop.wait(self._poll_interval):
            with self._lock:
                if self._aborted:
                    return
                if not self._active:
                    continue
                try:
                    foreground = int(self._foreground() or 0)
                except Exception:
                    foreground = 0
                if foreground != self.expected_hwnd:
                    self._abort_locked("focus_lost")
                    return
                if self._abort_if_expired_locked(self._clock()):
                    return
