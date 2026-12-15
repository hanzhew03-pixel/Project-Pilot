"""Offline v2 parent. No elevation, command construction or rule execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from tools import firewall_v2_preflight as preflight, mailbox


def _reserve_sequence(directory, request, sequence, attempt_id):
    # Sequence numbers are global across requests. Never remove a partial claim.
    path = directory / f"instruction-{sequence}.json"
    record = {"request": request, "sequence": sequence, "attempt_id": attempt_id,
              "locked_commit": preflight.LOCKED_COMMIT,
              "sha256": preflight.FULL_SHA256}
    try:
        with path.open("xb") as stream:
            stream.write(json.dumps(record, sort_keys=True).encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        return "sequence_reserved"
    except OSError:
        return "reservation_failed"
    return None


def prepare_once(repo_dir, request, sequence, review_endpoint):
    """Deliver the verified main block and registered ID once to an offline reviewer.

    The caller supplies a trusted checkout and a non-executing review callback.
    No successful result here constitutes permission to run a system operation.
    """
    if (type(request) is not str or not re.fullmatch(mailbox.REQUEST, request)
            or type(sequence) is not int or not 1 <= sequence <= 999999999
            or not callable(review_endpoint)):
        return {"ok": False, "status": "invalid_input"}
    try:
        repo = Path(repo_dir).resolve(strict=True)
        local = repo / ".pilot-local"
        directory = local / "firewall-attempts"
        for folder in (local, directory, local / "receipts"):
            info = folder.lstat()
            if (not stat.S_ISDIR(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                return {"ok": False, "status": "unsafe_directory"}
    except (OSError, TypeError, ValueError, RuntimeError):
        return {"ok": False, "status": "directory_unavailable"}

    # The ID is generated only after Git verification. Bind the instruction
    # before the final remote check so a stop or a crash cannot reopen it.
    reserved = None
    failure = None

    def claim():
        nonlocal reserved, failure
        token = preflight.new_attempt_id()
        failure = _reserve_sequence(directory, request, sequence, token)
        if failure is not None:
            raise RuntimeError("reservation rejected")
        reserved = token
        return token

    def deliver(candidate, token):
        block = candidate.blocks[1]
        if (reserved != token or block.name != "main" or block.index != 2
                or hashlib.sha256(block.text.encode("utf-8")).hexdigest()
                != preflight.BLOCK_SPECS[1]["sha256"]):
            raise ValueError("handoff mismatch")
        if review_endpoint(block, token) is not True:
            raise ValueError("review incomplete")

    result = preflight.run_parent_preflight(
        repo, directory, deliver, attempt_id_factory=claim,
        stop_check=preflight.make_receipt_mailbox_stop_check(repo, request, sequence),
    )
    if failure is not None:
        return {"ok": False, "status": failure}
    if not result["ok"]:
        return result
    return {"ok": True, "status": "offline_review_complete",
            "main_sha256": result["blocks"][1]["sha256"]}
