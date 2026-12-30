"""Mutual-exclusion lock for local Northstar server / Titanfall 2 sessions.

Prevents concurrent agents (e.g. Antigravity and Codex) from launching
conflicting Northstar or Titanfall 2 processes on the same Windows host.
Combines an atomic local lock file (logs/northstar_session.lock.json) with a
live Windows process scan.
"""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

DEFAULT_LOCK_PATH = Path(__file__).resolve().parents[1] / "logs" / "northstar_session.lock.json"
WATCHED_PROCESSES = (
    "northstarlauncher.exe",
    "northstardedicatedserver.exe",
    "titanfall2.exe",
    "r2ds.exe",
)


class NorthstarLockError(RuntimeError):
    """Raised when the Northstar local session lock cannot be acquired or released."""


def list_running_game_processes():
    """Return sorted list of active Titanfall 2 / Northstar executable names on Windows."""
    if os.name != "nt":
        return []
    proc = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise NorthstarLockError(f"tasklist failed with code {proc.returncode}")
    found = set()
    reader = csv.reader(io.StringIO(proc.stdout))
    for row in reader:
        if not row:
            continue
        exe = row[0].strip().lower()
        if exe in WATCHED_PROCESSES:
            found.add(row[0].strip())
    return sorted(found)


def _read_lock(lock_path):
    p = Path(lock_path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NorthstarLockError(f"corrupt lock file {p.name}: {exc}") from exc
    if not isinstance(data, dict) or "owner" not in data or "expires_epoch" not in data:
        raise NorthstarLockError(f"malformed lock file {p.name}")
    return data


def lock_status(*, lock_path=DEFAULT_LOCK_PATH, process_lister=list_running_game_processes, now_fn=time.time):
    """Return structured lock and process status without modifying anything."""
    now = float(now_fn())
    procs = list(process_lister())
    data = _read_lock(lock_path)
    expired = False
    remaining_s = 0.0
    if data is not None:
        remaining_s = float(data["expires_epoch"]) - now
        expired = remaining_s <= 0.0
    busy = bool(procs) or (data is not None and not expired)
    return {
        "busy": busy,
        "running_processes": procs,
        "lock": data,
        "lock_expired": expired,
        "remaining_s": round(max(0.0, remaining_s), 1),
    }


def acquire_lock(owner, purpose, *, ttl_s=900, lock_path=DEFAULT_LOCK_PATH,
                 process_lister=list_running_game_processes, now_fn=time.time):
    """Atomically acquire the local Northstar lock; fails closed if busy or game running."""
    if not isinstance(owner, str) or not owner.strip():
        raise ValueError("owner must be a non-empty string")
    if not isinstance(purpose, str) or not purpose.strip():
        raise ValueError("purpose must be a non-empty string")
    if not isinstance(ttl_s, (int, float)) or ttl_s <= 0 or ttl_s > 7200:
        raise ValueError("ttl_s must be in (0, 7200]")

    procs = list(process_lister())
    if procs:
        raise NorthstarLockError(f"refusing lock: active game/server processes detected: {procs}")

    p = Path(lock_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    now = float(now_fn())

    # Clear strictly expired stale lock only when no game process is running
    existing = _read_lock(p)
    if existing is not None:
        if float(existing["expires_epoch"]) > now:
            raise NorthstarLockError(
                f"lock already held by {existing['owner']!r} until {existing.get('expires_utc')} "
                f"(purpose={existing.get('purpose')!r})"
            )
        try:
            p.unlink()
        except FileNotFoundError:
            pass

    payload = {
        "owner": owner.strip(),
        "purpose": purpose.strip(),
        "pid": os.getpid(),
        "started_epoch": now,
        "expires_epoch": now + float(ttl_s),
        "started_utc": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
        "expires_utc": datetime.fromtimestamp(now + float(ttl_s), tz=timezone.utc).isoformat(),
        "ttl_s": float(ttl_s),
    }
    raw = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    try:
        fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise NorthstarLockError("concurrent lock acquisition race detected") from exc
    try:
        os.write(fd, raw)
    finally:
        os.close(fd)
    return payload


def release_lock(owner, *, lock_path=DEFAULT_LOCK_PATH, process_lister=list_running_game_processes):
    """Release the lock only if held by owner and no game processes remain running."""
    if not isinstance(owner, str) or not owner.strip():
        raise ValueError("owner must be a non-empty string")
    procs = list(process_lister())
    if procs:
        raise NorthstarLockError(f"cannot release lock while game/server processes are still running: {procs}")
    p = Path(lock_path)
    existing = _read_lock(p)
    if existing is None:
        return {"released": False, "reason": "no_lock_present"}
    if existing["owner"] != owner.strip():
        raise NorthstarLockError(f"lock owned by {existing['owner']!r}, cannot be released by {owner!r}")
    p.unlink()
    return {"released": True, "owner": owner.strip()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p_acq = sub.add_parser("acquire")
    p_acq.add_argument("--owner", required=True)
    p_acq.add_argument("--purpose", required=True)
    p_acq.add_argument("--ttl", type=float, default=900.0)
    p_rel = sub.add_parser("release")
    p_rel.add_argument("--owner", required=True)

    args = parser.parse_args(argv)
    try:
        if args.cmd == "status":
            res = lock_status()
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 1 if res["busy"] else 0
        if args.cmd == "acquire":
            res = acquire_lock(args.owner, args.purpose, ttl_s=args.ttl)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "release":
            res = release_lock(args.owner)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
    except (NorthstarLockError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
