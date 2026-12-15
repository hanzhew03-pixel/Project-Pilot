"""Offline read-only preflight for the locked v2 integration candidate Git blob."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

try:
    from tools import mailbox as _mailbox
except ImportError:
    import mailbox as _mailbox

LOCKED_COMMIT = "9ea8f021959a3f12c2cd2df6e1cfb45e7fb3e344"
CANDIDATE_PATH = "docs/firewall_v2_integration_candidate.md"
FULL_SHA256 = "b74815e30e004d04193b31709e61dbcef5069119e762dec2bf9ad7c42ab81a6f"
FULL_BYTES = 42271
BLOCK_SPECS = (
    {
        "index": 1,
        "name": "parent",
        "chars": 2566,
        "bytes": 2740,
        "sha256": "f515e6314ebad6a45e376d43461b73ea55c89806d42e786305ee88f4a076b423",
    },
    {
        "index": 2,
        "name": "main",
        "chars": 16900,
        "bytes": 16900,
        "sha256": "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5",
    },
    {
        "index": 3,
        "name": "recovery",
        "chars": 9024,
        "bytes": 9024,
        "sha256": "c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464",
    },
)
BLOCK_RE = re.compile(r"```powershell\r?\n(.*?)\r?\n```", re.S)
ATTEMPT_RE = re.compile(r"\A[0-9a-f]{32}\Z")
GIT_TIMEOUT = 30


def _fail(status):
    return {"ok": False, "status": status}


@dataclass(frozen=True, repr=False)
class _VerifiedBlock:
    index: int
    name: str
    text: str
    chars: int
    bytes: int
    sha256: str

    def summary(self):
        return {
            "index": self.index,
            "name": self.name,
            "chars": self.chars,
            "bytes": self.bytes,
            "sha256": self.sha256,
        }


@dataclass(frozen=True, repr=False)
class _VerifiedCandidate:
    raw_blob: bytes
    full_bytes: int
    full_sha256: str
    blocks: tuple

    def summary(self):
        return {
            "ok": True,
            "status": "ok",
            "full_bytes": self.full_bytes,
            "full_sha256": self.full_sha256,
            "blocks": [block.summary() for block in self.blocks],
        }

    def __repr__(self):
        return (
            f"_VerifiedCandidate(full_bytes={self.full_bytes}, "
            f"full_sha256={self.full_sha256!r}, blocks={len(self.blocks)})"
        )


def _verify_raw_candidate(raw):
    if not isinstance(raw, (bytes, bytearray)):
        return _fail("git_failed")
    raw = bytes(raw)
    if len(raw) != FULL_BYTES or hashlib.sha256(raw).hexdigest() != FULL_SHA256:
        return _fail("hash_mismatch")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return _fail("invalid_encoding")
    if text.startswith("\ufeff"):
        return _fail("invalid_encoding")
    blocks = BLOCK_RE.findall(text)
    if len(blocks) != 3:
        return _fail("block_count_invalid")
    verified_blocks = []
    for spec, block in zip(BLOCK_SPECS, blocks):
        normalized = block.replace("\r\n", "\n").strip()
        encoded = normalized.encode("utf-8")
        if (len(normalized) != spec["chars"] or len(encoded) != spec["bytes"]
                or hashlib.sha256(encoded).hexdigest() != spec["sha256"]):
            return _fail("block_mismatch")
        verified_blocks.append(_VerifiedBlock(
            index=spec["index"],
            name=spec["name"],
            text=normalized,
            chars=len(normalized),
            bytes=len(encoded),
            sha256=spec["sha256"],
        ))
    return _VerifiedCandidate(
        raw_blob=raw,
        full_bytes=len(raw),
        full_sha256=FULL_SHA256,
        blocks=tuple(verified_blocks),
    )


def verify_candidate_blob(raw):
    """Verify one raw Git blob; return only fixed status plus lengths/digests."""
    result = _verify_raw_candidate(raw)
    if isinstance(result, _VerifiedCandidate):
        return result.summary()
    return result


def _read_locked_blob(repo_dir):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    command = ["git", "cat-file", "blob", f"{LOCKED_COMMIT}:{CANDIDATE_PATH}"]
    try:
        completed = subprocess.run(
            command,
            cwd=os.fspath(repo_dir),
            capture_output=True,
            timeout=GIT_TIMEOUT,
            check=False,
            shell=False,
            env=env,
        )
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0 or completed.stdout is None:
        return None
    return bytes(completed.stdout)


def _load_verified_candidate(repo_dir):
    """Internal single-read flow: read locked blob once and verify into memory."""
    raw = _read_locked_blob(repo_dir)
    if raw is None:
        return None, _fail("git_failed")
    result = _verify_raw_candidate(raw)
    if isinstance(result, _VerifiedCandidate):
        return result, result.summary()
    return None, result


def verify_locked_candidate(repo_dir):
    """Read the locked Git object with cwd=known repo dir; no HEAD/worktree fallback."""
    _candidate, summary = _load_verified_candidate(repo_dir)
    return summary


def new_attempt_id():
    return secrets.token_hex(16)


def register_attempt_exclusive(attempts_dir, attempt_id, record=None):
    """Exclusively create an attempt record; existing files are never modified."""
    if type(attempt_id) is not str or ATTEMPT_RE.fullmatch(attempt_id) is None:
        return _fail("invalid_attempt_id")
    if record is None:
        record = {"attempt_id": attempt_id, "state": "attempting"}
    if type(record) is not dict:
        return _fail("invalid_record")
    payload = dict(record)
    for key, expected in (("attempt_id", attempt_id), ("locked_commit", LOCKED_COMMIT)):
        value = payload.setdefault(key, expected)
        if type(value) is not str or value != expected:
            return _fail("invalid_record")
    try:
        data = (json.dumps(payload, ensure_ascii=False, sort_keys=True,
                           allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        return _fail("invalid_record")
    try:
        target = Path(attempts_dir) / (attempt_id + ".json")
        with target.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError:
        return _fail("already_exists")
    except (OSError, TypeError, ValueError):
        return _fail("write_failed")
    return {"ok": True, "status": "registered"}


def preflight_and_register(repo_dir, attempts_dir, attempt_id, record=None):
    """Offline-only order: verify locked Git object first, then register exclusively."""
    preflight = verify_locked_candidate(repo_dir)
    if not preflight.get("ok"):
        return preflight
    registered = register_attempt_exclusive(attempts_dir, attempt_id, record)
    if not registered.get("ok"):
        return registered
    return {
        "ok": True,
        "status": "preflight_registered",
        "full_bytes": preflight["full_bytes"],
        "full_sha256": preflight["full_sha256"],
        "blocks": preflight["blocks"],
    }


def run_parent_preflight(repo_dir, attempts_dir, endpoint, *, stop_check,
                         attempt_id_factory=None):
    """Offline parent integration: one Git read, immutable memory content, register, STOP, harmless endpoint."""
    if not callable(endpoint):
        return _fail("invalid_endpoint")
    if not callable(stop_check):
        return _fail("invalid_stop_check")
    if attempt_id_factory is None:
        attempt_id_factory = new_attempt_id
    if not callable(attempt_id_factory):
        return _fail("invalid_attempt_factory")
    candidate, summary = _load_verified_candidate(repo_dir)
    if candidate is None:
        return summary
    try:
        attempt_id = attempt_id_factory()
    except Exception:
        return _fail("attempt_id_failed")
    record = {
        "state": "attempting",
        "full_sha256": FULL_SHA256,
        "flow": "parent_preflight_integration",
    }
    registered = register_attempt_exclusive(attempts_dir, attempt_id, record)
    if not registered.get("ok"):
        return registered
    try:
        # Only an explicit boolean False clears the gate. Never coerce mailbox codes.
        stopped = stop_check() is not False
    except Exception:
        stopped = True
    if stopped:
        return _fail("stopped")
    try:
        endpoint(candidate, attempt_id)
    except Exception:
        return _fail("endpoint_failed")
    return {
        "ok": True,
        "status": "preflight_endpoint_reached",
        "full_bytes": summary["full_bytes"],
        "full_sha256": summary["full_sha256"],
        "blocks": summary["blocks"],
    }


def _unique_status_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate status field")
        fields[key] = value
    return fields


def _reject_non_json_number(_value):
    raise ValueError("invalid status number")


def _parse_status(text):
    return json.loads(
        text,
        object_pairs_hook=_unique_status_fields,
        parse_constant=_reject_non_json_number,
    )


def _instruction_header(body):
    header, _separator, message = body.partition("\n")
    match = re.fullmatch(
        r"# ([1-9][0-9]{0,8}) (" + _mailbox.REQUEST + ")", header
    )
    if match is None or not message.strip():
        return None
    return int(match.group(1)), match.group(2)


def _fetch_main_tip(repo_dir, timeout):
    _mailbox.git(
        "fetch", "--quiet", "--no-tags", "origin",
        "refs/heads/main:refs/remotes/origin/main",
        timeout=timeout, root=repo_dir,
    )
    tip = _mailbox.git(
        "rev-parse", "refs/remotes/origin/main", root=repo_dir
    ).strip()
    if re.fullmatch(r"[0-9a-f]{40}", tip) is None:
        raise ValueError("invalid tip")
    return tip


def _snapshot_is_clear(repo_dir, tip, expected_request, expected_sequence,
                       expected_instruction_sha256):
    stop_files = _mailbox.git(
        "ls-tree", "--name-only", tip, "--", _mailbox.BOX + "STOP.md",
        root=repo_dir,
    ).strip()
    if stop_files:
        return False
    status = _parse_status(_mailbox.read(tip, _mailbox.STATUS, root=repo_dir))
    if type(status) is not dict:
        return False
    if status.get("request") != expected_request:
        return False
    if status.get("state") != "active":
        return False
    received = status.get("received")
    if type(received) is not int or received != expected_sequence:
        return False
    if "holds" not in status:
        return False
    holds = status.get("holds")
    if type(holds) is not list or holds != []:
        return False
    body = _mailbox.read(tip, _mailbox.INBOX, root=repo_dir)
    if _instruction_header(body) != (expected_sequence, expected_request):
        return False
    if hashlib.sha256(body.encode("utf-8")).hexdigest() != expected_instruction_sha256:
        return False
    return True


def mailbox_clearance_check(repo_dir, expected_request, expected_sequence,
                            expected_instruction_sha256, *, timeout=20):
    """Return strict boolean False only for one verified clear active mailbox snapshot;
    default is True (stop). All reads come from the same fetched remote main commit."""
    try:
        if type(expected_request) is not str or re.fullmatch(
                _mailbox.REQUEST, expected_request) is None:
            return True
        if type(expected_sequence) is not int or expected_sequence < 1:
            return True
        if type(expected_instruction_sha256) is not str or re.fullmatch(
                r"[0-9a-f]{64}", expected_instruction_sha256) is None:
            return True
        tip = _fetch_main_tip(repo_dir, timeout)
        return False if _snapshot_is_clear(
            repo_dir, tip, expected_request, expected_sequence,
            expected_instruction_sha256,
        ) else True
    except Exception:
        return True


def make_mailbox_stop_check(repo_dir, expected_request, expected_sequence,
                            expected_instruction_sha256, *, timeout=20):
    def stop_check():
        return mailbox_clearance_check(
            repo_dir, expected_request, expected_sequence,
            expected_instruction_sha256, timeout=timeout,
        )
    return stop_check


def receipt_clearance_check(repo_dir, expected_request, expected_sequence,
                            *, timeout=20):
    """Derive expected claim version hash from the local receipt's source commit
    and verify current remote main snapshot from the same single fetch."""
    try:
        if type(expected_request) is not str or re.fullmatch(
                _mailbox.REQUEST, expected_request) is None:
            return True
        if type(expected_sequence) is not int or expected_sequence < 1:
            return True
        receipt_path = (
            Path(repo_dir) / ".pilot-local" / "receipts"
            / (str(expected_sequence) + ".txt")
        )
        raw_receipt = receipt_path.read_bytes().decode("utf-8")
        normalized = raw_receipt.replace("\r\n", "\n")
        if "\r" in normalized or not normalized.endswith("\n"):
            return True
        if normalized.count("\n") != 1:
            return True
        parts = normalized[:-1].split(" ")
        if len(parts) != 2:
            return True
        receipt_request, source_commit = parts
        if receipt_request != expected_request:
            return True
        if re.fullmatch(r"[0-9a-f]{40}", source_commit) is None:
            return True
        tip = _fetch_main_tip(repo_dir, timeout)
        if _mailbox.git(
                "cat-file", "-t", source_commit, root=repo_dir
        ).strip() != "commit":
            return True
        _mailbox.git(
            "merge-base", "--is-ancestor", source_commit, tip, root=repo_dir
        )
        source_status = _parse_status(
            _mailbox.read(source_commit, _mailbox.STATUS, root=repo_dir)
        )
        if type(source_status) is not dict:
            return True
        if source_status.get("request") != expected_request:
            return True
        source_received = source_status.get("received")
        if type(source_received) is not int or source_received != expected_sequence - 1:
            return True
        if source_status.get("state") not in ("waiting", "active"):
            return True
        source_body = _mailbox.read(source_commit, _mailbox.INBOX, root=repo_dir)
        if _instruction_header(source_body) != (expected_sequence, expected_request):
            return True
        source_hash = hashlib.sha256(source_body.encode("utf-8")).hexdigest()
        return False if _snapshot_is_clear(
            repo_dir, tip, expected_request, expected_sequence, source_hash
        ) else True
    except Exception:
        return True


def make_receipt_mailbox_stop_check(repo_dir, expected_request,
                                    expected_sequence, *, timeout=20):
    def stop_check():
        return receipt_clearance_check(
            repo_dir, expected_request, expected_sequence, timeout=timeout,
        )
    return stop_check


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) > 1:
        result = _fail("invalid_arguments")
    else:
        try:
            repo_dir = Path(args[0]) if args else Path(__file__).resolve().parents[1]
        except (OSError, TypeError, ValueError):
            repo_dir = None
        result = (_fail("git_failed") if repo_dir is None
                  else verify_locked_candidate(repo_dir))
    sys.stdout.write(json.dumps(result, ensure_ascii=True, sort_keys=True) + "\n")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
