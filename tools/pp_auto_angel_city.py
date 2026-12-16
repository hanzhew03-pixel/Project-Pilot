"""鼠标 UI 宏：从桌面快捷方式启动 Northstar，进入天使城私人比赛。

仅使用鼠标点击游戏界面菜单，不向游戏输入控制台命令，不发起网络连接命令。
运行后脚本会保持游戏打开并停留在对局中；失败时不会重试或关闭游戏。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "pp_auto_angel_city.log"
CREATE_NO_WINDOW = 0x08000000
BASELINE_W = 2066
BASELINE_H = 1193

# 坐标按本机游戏窗口 (0,0,2066,1193) 标定；窗口位置/大小变化时按比例换算。
# (步骤名, x, y, 点击后等待秒数；None 表示等待地图加载日志)
STEPS = [
    ("select_multiplayer", 600, 840, 1.0),
    ("launch_northstar", 550, 900, 11.0),
    ("private_match", 510, 360, 7.0),
    ("map_tab", 300, 435, 1.2),
    ("angel_city", 330, 1015, 1.2),
    ("start_match", 300, 275, None),
]

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.SetProcessDPIAware()

HWND = wintypes.HWND
user32.GetForegroundWindow.restype = HWND
user32.GetWindowRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.SwitchToThisWindow.argtypes = [HWND, wintypes.BOOL]
user32.ShowWindow.argtypes = [HWND, ctypes.c_int]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
user32.MessageBoxW.argtypes = [HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
user32.MessageBoxW.restype = ctypes.c_int
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


def log(message: str) -> None:
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {message}\n")
    except OSError:
        pass


def popup(message: str) -> None:
    try:
        user32.MessageBoxW(None, message, "Project Pilot 天使城自动开局", 0x10)
    except Exception:
        pass


def find_desktop_shortcut() -> Path | None:
    desktop = Path(os.environ.get("USERPROFILE", "")) / "Desktop"
    preferred = desktop / "NorthstarLauncher.exe.lnk"
    if preferred.is_file():
        return preferred
    if desktop.is_dir():
        for item in sorted(desktop.glob("*.lnk")):
            if "northstar" in item.name.lower():
                return item
    return None


def resolve_game_log_dir(shortcut: Path) -> Path | None:
    env = os.environ.copy()
    env["PP_SHORTCUT"] = str(shortcut)
    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        "$s = $ws.CreateShortcut($env:PP_SHORTCUT); "
        "Write-Output $s.TargetPath; Write-Output $s.WorkingDirectory"
    )
    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", script],
            env=env,
            creationflags=CREATE_NO_WINDOW,
            timeout=15,
        )
    except Exception:
        return None
    lines = raw.decode("utf-8", errors="replace").splitlines()
    for line in lines:
        candidate = Path(line.strip())
        if candidate.is_file():
            log_dir = candidate.parent / "R2Northstar" / "logs"
            if log_dir.is_dir():
                return log_dir
    return None


def list_game_pids() -> list[int]:
    try:
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-Process -Name Titanfall2,NorthstarLauncher,r2ds -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id",
            ],
            creationflags=CREATE_NO_WINDOW,
            timeout=15,
        )
        return sorted(int(x) for x in out.decode("utf-8", "ignore").split() if x.strip().isdigit())
    except Exception:
        return []


def find_game_windows() -> list[int]:
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)
    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        if "titanfall 2" in title.value.lower() and cls.value == "Respawn001":
            found.append(hwnd)
        return True

    user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM), wintypes.LPARAM]
    user32.EnumWindows(callback, 0)
    return found


def wait_for_game_window(timeout: float) -> int | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        windows = find_game_windows()
        if windows:
            return windows[0]
        time.sleep(0.25)
    return None


def focus_game() -> int | None:
    windows = find_game_windows()
    if not windows:
        return None
    hwnd = windows[0]
    if user32.GetForegroundWindow() == hwnd:
        return hwnd
    # 使用普通窗口激活方式，不向游戏发送控制台命令。
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    user32.ShowWindow(hwnd, 9)
    user32.BringWindowToTop(hwnd)
    foreground = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    fg_tid = user32.GetWindowThreadProcessId(foreground, ctypes.byref(pid)) if foreground else 0
    cur_tid = kernel32.GetCurrentThreadId()
    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
    user32.SetForegroundWindow(hwnd)
    if attached:
        user32.AttachThreadInput(cur_tid, fg_tid, False)
    time.sleep(0.25)
    if user32.GetForegroundWindow() != hwnd:
        user32.SwitchToThisWindow(hwnd, True)
        time.sleep(0.25)
    if user32.GetForegroundWindow() != hwnd:
        user32.ShowWindow(hwnd, 6)
        time.sleep(0.2)
        user32.ShowWindow(hwnd, 9)
        time.sleep(0.35)
    if user32.GetForegroundWindow() != hwnd:
        return None
    time.sleep(0.2)
    return hwnd


def game_window_rect(hwnd: int | None = None) -> tuple[int, int, int, int]:
    if hwnd is None:
        windows = find_game_windows()
        if windows:
            hwnd = windows[0]
    if hwnd is not None:
        rect = wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if width > 0 and height > 0:
                return rect.left, rect.top, width, height
    return 0, 0, BASELINE_W, BASELINE_H


def scale_point(x: int, y: int, hwnd: int | None = None) -> tuple[int, int]:
    left, top, width, height = game_window_rect(hwnd)
    return left + round(x * width / BASELINE_W), top + round(y * height / BASELINE_H)


def click_game(x: int, y: int) -> bool:
    hwnd = focus_game()
    if hwnd is None:
        return False
    sx, sy = scale_point(x, y, hwnd)
    user32.SetCursorPos(sx, sy)
    user32.mouse_event(0x0001, 0, 0, 0, 0)
    time.sleep(0.15)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.09)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.2)
    return True


def new_logs(before_names: set[str], log_dir: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for path in sorted(log_dir.glob("nslog*.txt"), key=lambda p: p.stat().st_mtime):
            if path.name in before_names:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if text:
                result[path.name] = text
    except OSError:
        pass
    return result


def wait_for_auth(log_dir: Path, before_names: set[str], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        joined = "\n".join(new_logs(before_names, log_dir).values())
        if (
            "Northstar origin authentication completed successfully!" in joined
            and (
                "Done loading verified mods list." in joined
                or "Fetching mods list failed" in joined
            )
        ):
            return True
        if not find_game_windows() and not list_game_pids():
            return False
        time.sleep(0.25)
    return False


def wait_for_match_started(
    log_dir: Path,
    before_names: set[str],
    baseline_len: dict[str, int],
    timeout: float = 100.0,
) -> bool:
    # 以点击 START MATCH 前的日志长度为基线，仅接受之后追加的加载记录。
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        appended_parts: list[str] = []
        for name, text in new_logs(before_names, log_dir).items():
            start = baseline_len.get(name, 0)
            appended_parts.append(text[start:] if start <= len(text) else text)
        appended = "\n".join(appended_parts)
        if (
            "UpdateLoadingLevelName: mp_angel_city" in appended
            and "ClientCodeCallback_MapSpawn called" in appended
        ):
            return True
        if not find_game_windows() and not list_game_pids():
            return False
        time.sleep(0.25)
    return False


def run() -> int:
    log("开始：桌面快捷方式 + 鼠标 UI 自动进入天使城私人比赛")
    shortcut = find_desktop_shortcut()
    if shortcut is None:
        log("失败：未找到桌面 Northstar 快捷方式")
        popup("未找到桌面 Northstar 快捷方式，未启动游戏。")
        return 1
    if list_game_pids():
        log("失败：已有游戏/专服进程在运行，未重复启动")
        popup("检测到游戏或专服已经在运行，脚本不会重复启动。")
        return 1
    log_dir = resolve_game_log_dir(shortcut)
    if log_dir is None:
        log("失败：无法从快捷方式解析游戏日志目录")
        popup("无法读取桌面快捷方式指向的游戏目录，未启动游戏。")
        return 1
    before_names = {p.name for p in log_dir.glob("nslog*.txt")}
    try:
        os.startfile(str(shortcut))  # 与双击桌面快捷方式相同
    except OSError as exc:
        log(f"失败：启动桌面快捷方式异常 {type(exc).__name__}")
        popup("启动桌面快捷方式失败，未进入游戏。")
        return 1
    log("已通过桌面快捷方式启动，等待窗口与认证")
    if wait_for_game_window(100.0) is None:
        log("失败：等待游戏窗口超时")
        popup("等待游戏窗口超时，未完成自动操作。")
        return 1
    if not wait_for_auth(log_dir, before_names, 120.0):
        log("失败：等待认证/模组加载超时或游戏提前退出")
        popup("等待游戏认证超时，未完成自动操作。")
        return 1
    log("认证完成，开始鼠标点击菜单")
    time.sleep(5.0)
    for name, x, y, wait_s in STEPS:
        if not find_game_windows():
            log(f"失败：步骤 {name} 前游戏窗口已消失")
            popup("游戏窗口已消失，自动操作已停止。")
            return 1
        baseline_len: dict[str, int] = {}
        if name == "start_match":
            baseline_len = {
                log_name: len(text)
                for log_name, text in new_logs(before_names, log_dir).items()
            }
        if not click_game(x, y):
            log(f"失败：步骤 {name} 无法聚焦游戏窗口")
            popup("无法把游戏窗口切到前台，自动操作已停止。")
            return 1
        log(f"点击 {name} ({x},{y})")
        if name == "start_match":
            if not wait_for_match_started(log_dir, before_names, baseline_len, 100.0):
                log("失败：点击开始后等待天使城地图加载超时或游戏退出")
                popup("点击开始后未在限定时间内检测到天使城地图加载，请检查游戏画面。")
                return 1
            time.sleep(2.0)
        else:
            time.sleep(wait_s)
    if not find_game_windows():
        log("失败：开局后游戏窗口消失")
        popup("开局后游戏窗口消失，请检查游戏状态。")
        return 1
    log("成功：已进入天使城私人比赛（游戏保持打开）")
    return 0


def main(argv: list[str]) -> int:
    if "--dry-run" in argv:
        left, top, width, height = game_window_rect(None)
        print(f"dry-run window=({left},{top},{width},{height}) baseline={BASELINE_W}x{BASELINE_H}")
        for name, x, y, wait_s in STEPS:
            sx, sy = scale_point(x, y, None)
            wait_text = "wait_log" if wait_s is None else f"wait={wait_s}s"
            print(f"{name}: ({x},{y}) -> ({sx},{sy}) {wait_text}")
        return 0
    try:
        return run()
    except Exception as exc:
        log(f"失败：未预期异常 {type(exc).__name__}")
        if "--no-popup" not in argv:
            popup("自动操作发生异常，已停止。")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
