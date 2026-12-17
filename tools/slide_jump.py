"""v2 事件时序筛查，输入仅为已校验的单段观测，不生成动作。"""
from collections import Counter
from math import hypot

# 按 041 的 60 Hz 配置提出首轮时间窗，允许六位小数时间戳的舍入误差。
TICK = 1 / 60
EPS = 1e-6
NEEDED = {"land", "jump", "jump_press", "double_jump", "wall_start", "wall_end"}
BREAKS = {"double_jump", "wall_start", "wall_end"}


def _mode(row):
    if row["crouch_down"] is not None:
        return "held" if row["crouch_down"] else None
    return "pose_only" if row["crouched"] else None


def _speed(row):
    return hypot(*row["velocity"][:2])


class SlideJumpHints:
    """每次触地只配对一次。再次触地才完成一个环节，未闭合的不计入连跳。"""

    def __init__(self, reference):
        self.reference = reference
        self.stats = {key: Counter() for key in ("held", "pose_only")}
        self.available = set()
        self._reset()

    def _reset(self):
        self.released = False
        self.pending = None
        self.last_press = None
        self.chain = 0
        self.flight = None

    def add(self, prev, row):
        if not NEEDED.issubset(row["channels"]):
            return
        mode = _mode(row)
        if row["forward"] is not None:
            if row["crouch_down"] is not None:
                self.available.add("held")
            elif row["crouched"] is not None:
                self.available.add("pose_only")
        if prev is None:
            return
        valid = (row["time_s"] - prev["time_s"] <= .125
                 and all(r["wall_running"] is False and r["grounded"] is not None
                         for r in (prev, row))
                 and not any(e["kind"] in BREAKS for e in row["events"]))
        if not valid or row["forward"] != 0:
            self._reset()
            return
        # 允许先松前进、稍后才开始按蹲。不能把先前连跳的松键证据带入新一串。
        if mode is None or mode != _mode(prev) or prev["forward"] != 0:
            carry = self.released and _mode(prev) is None
            self._reset()
            self.released = (
                (carry or (prev["forward"] is not None and prev["forward"] > 0))
                and prev["grounded"] is False and row["grounded"] is False
                and _speed(prev) > self.reference and _speed(row) > self.reference
                and not any(e["kind"] == "land" for e in row["events"])
            )
            return

        stats = self.stats[mode]
        events = row["events"]
        if sum(e["kind"] == "land" for e in events) > 1:
            self._reset()
            return
        # 一次落地可能跨行收到 jump_press 和 jump。用游戏时间，不用行号配对。
        for e in events:
            kind, t = e["kind"], e["time_s"]
            if kind == "land":
                if self.flight is not None and self.flight["air"] and prev["grounded"] is False:
                    self.chain += 1
                    stats["completed"] += 1
                    if self.released:
                        stats["completed_after_axis_release"] += 1
                        stats["longest_after_axis_release"] = max(
                            stats["longest_after_axis_release"], self.chain)
                    stats["longest"] = max(stats["longest"], self.chain)
                    stats["ratio_sum"] += _speed(row) / self.flight["speed"]
                else:
                    self.chain = 0
                self.flight = None
                if self.pending:
                    self.chain = 0
                self.pending = None
                if prev["grounded"] is False and _speed(prev) > self.reference:
                    stats["approaches"] += 1
                    stats["approaches_after_axis_release"] += int(self.released)
                    self.pending = {"land": t, "speed": _speed(prev), "pressed": False}
                    if self.last_press is not None and t - self.last_press <= TICK + EPS:
                        self.pending["pressed"] = True
                        stats["timed_presses"] += 1
                self.last_press = None
            elif kind == "jump_press":
                if self.pending and t - self.pending["land"] <= TICK + EPS:
                    if not self.pending["pressed"]:
                        self.pending["pressed"] = True
                        stats["timed_presses"] += 1
                else:
                    self.last_press = t
            elif kind == "jump":
                if (self.pending and self.pending["pressed"]
                        and t - self.pending["land"] <= 2 * TICK + EPS):
                    self.flight = {"speed": self.pending["speed"], "air": False, "jump": t}
                    stats["takeoffs"] += 1
                else:
                    self.flight = None
                    self.chain = 0
                self.pending = None
                self.last_press = None
        if self.pending and row["time_s"] - self.pending["land"] > 2 * TICK + EPS:
            self.pending = None
            self.chain = 0
        if self.pending is None and self.flight is None and row["grounded"] is True:
            self._reset()
        if self.flight is not None:
            if not self.flight["air"] and row["time_s"] - self.flight["jump"] > .125 + EPS:
                self._reset()
            elif row["grounded"] is False:
                self.flight["air"] = True
            elif self.flight["air"] or row["time_s"] - self.flight["jump"] > TICK + EPS:
                self._reset()

    def summary(self):
        result = {}
        for key, counts in self.stats.items():
            if key not in self.available:
                result[key] = None
                continue
            result[key] = {k: counts[k] for k in (
                "approaches", "approaches_after_axis_release", "timed_presses",
                "takeoffs", "completed", "longest", "completed_after_axis_release",
                "longest_after_axis_release")}
            result[key]["mean_speed_ratio"] = (counts["ratio_sum"] / counts["completed"]
                                               if counts["completed"] else None)
        return result
