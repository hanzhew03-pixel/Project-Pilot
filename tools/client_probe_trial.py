"""Offline rehearsal of one trial window and temporary-fixture staging/restore.

No game/server/launcher is started and no real process or game directory is
touched. TrialSupervisor accepts an injected monotonic clock and a fake process
with only two methods: request_console_quit() and poll_exit(). It never sleeps,
kills, retries cleanup, or uses client Time/frame counts. A single 60 s deadline
is fixed before preparation and never extended. Feedback 250 ms protection is a
separate concern (see FEEDBACK_GUARD_NS/docstring), not a substitute for the
wall-clock deadline. At/after the deadline no more output is accepted. If
process exit cannot be confirmed, the scene is preserved for manual handling
and probe-stop risk is listed separately.

The optional injected stop_channel models sending the existing console command
"script_client PP_ClientProbe_Destroy()" (public Northstar v1.31.16 source:
script_client executes client Squirrel code synchronously; the frozen 0.1.2
probe already exports global PP_ClientProbe_Destroy, which latches active=false
and emitted=true before emitting its terminal summary). A stop request, its
echo, a rejected late log, a wake budget, or quit echo is never treated as
proof that client reads stopped; only a valid terminal summary accepted before
the deadline (or a confirmed process exit before the deadline) is recorded as
stopped-reading evidence, separately from process exit.

FixtureRehearsal operates only under a freshly supplied empty temporary root:
it renders the unchanged 0.1.2 template with a synthetic round, writes an LF
hash manifest, simulates deployment into a fresh target and restores only when
exit is confirmed normally and every expected file is unchanged with no extras,
links or reparse points. Otherwise it preserves the scene and never deletes
unknown content.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

if __package__:
    from .client_probe_log_extract import extract_summary
else:  # Direct invocation is not used; tests import the module.
    from client_probe_log_extract import extract_summary

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "northstar" / "drafts" / "client_probe_0.1.2"
ROUND_RE = re.compile(r"\A[0-9a-f]{32}\Z")
DURATION_NS = 60_000_000_000
FEEDBACK_GUARD_NS = 250_000_000
# Existing client VM command plus the frozen 0.1.2 global Destroy callback.
# This is only a command string for an injected fake channel, not real input.
STOP_COMMAND = "script_client PP_ClientProbe_Destroy()"
TARGET_REL = Path("simulated_game/R2Northstar/mods/ProjectPilot.ClientObservation.Draft")
STAGING_REL = Path("staging/ProjectPilot.ClientObservation.Draft")
MANIFEST_NAME = "hash_manifest.json"
FILES = ("mod.json", "mod/scripts/vscripts/pp_client_probe.gnut")


class TrialError(ValueError):
    pass


def _is_reparse(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attributes = getattr(info, "st_file_attributes", 0)
    flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attributes & flag) or os.path.islink(path)


def _exists_or_link(path):
    return os.path.lexists(path) or _is_reparse(path)


class TrialSupervisor:
    """One-shot 60 s rehearsal supervisor with injected clock/fake process."""

    def __init__(self, round_id, process, clock, stop_channel=None):
        if not isinstance(round_id, str) or not ROUND_RE.fullmatch(round_id):
            raise TrialError("invalid round id")
        if not callable(clock):
            raise TrialError("invalid clock")
        if stop_channel is not None and not callable(stop_channel):
            raise TrialError("invalid stop channel")
        for name in ("request_console_quit", "poll_exit"):
            if not callable(getattr(process, name, None)):
                raise TrialError("invalid process adapter")
        start = clock()
        if type(start) is not int or start < 0:
            raise TrialError("invalid clock value")
        self._round = round_id
        self._process = process
        self._clock = clock
        self._last_now = start
        self._start_ns = start
        self.deadline_ns = start + DURATION_NS
        self._buffer = bytearray()
        self.accepted_chunks = 0
        self.accepted_bytes = 0
        self.late_rejected_chunks = 0
        self.late_rejected_bytes = 0
        self.expired = False
        self._accepting = True
        self._finished = False
        self._result = None
        self._issues = []
        self._stages = {}
        self._cleanup_requests = 0
        self._summary = None
        self._summary_state = None
        self._stop_channel = stop_channel
        self._stop_requested = False
        self._stop_request_count = 0
        self._stop_request_offset_ns = None
        self._stop_request_error = False
        self._reading_stopped = False
        self._stop_evidence = None

    def _add_issue(self, issue):
        if issue not in self._issues:
            self._issues.append(issue)

    def _now(self):
        now = self._clock()
        if type(now) is not int or now < self._last_now:
            raise TrialError("clock rollback")
        self._last_now = now
        return now

    def _expire_if_due(self, now):
        if now >= self.deadline_ns:
            self.expired = True
            self._accepting = False
            return True
        return False

    def remaining_ns(self):
        now = self._now()
        if now >= self.deadline_ns:
            self._expire_if_due(now)
            return 0
        return self.deadline_ns - now

    def _stage(self, name):
        if self._finished:
            raise TrialError("already finished")
        now = self._now()
        if self._expire_if_due(now):
            self._add_issue("deadline_expired")
            return False
        if name not in self._stages:
            self._stages[name] = now - self._start_ns
        return True

    def note_prepare(self):
        return self._stage("prepare")

    def note_launch(self):
        return self._stage("launch")

    def note_go(self):
        return self._stage("go")

    def offer_output(self, chunk):
        if isinstance(chunk, str):
            try:
                data = chunk.encode("ascii")
            except UnicodeEncodeError:
                raise TrialError("output chunk must be ASCII")
        elif isinstance(chunk, (bytes, bytearray)):
            data = bytes(chunk)
        else:
            raise TrialError("invalid output chunk")
        now = self._now()
        if self._finished or not self._accepting or self._expire_if_due(now):
            self.late_rejected_chunks += 1
            self.late_rejected_bytes += len(data)
            self._add_issue("late_data_rejected")
            return False
        self._buffer.extend(data)
        self.accepted_chunks += 1
        self.accepted_bytes += len(data)
        return True

    @staticmethod
    def _classify_error(error):
        message = str(error)
        if "multiple current" in message:
            return "duplicate_or_failure_then_success"
        if "other round" in message or "other protocol" in message:
            return "other_round_or_protocol"
        if "split protocol marker" in message or "malformed or split" in message:
            return "split_or_malformed_marker"
        if "missing current" in message:
            return "missing_output"
        return "output_rejected"

    def _poll_exit(self):
        raw = self._process.poll_exit()
        if (not isinstance(raw, tuple) or len(raw) != 2
                or type(raw[0]) is not bool):
            raise TrialError("invalid exit poll result")
        confirmed, code = raw
        if confirmed and (type(code) is not int or code < 0):
            raise TrialError("invalid exit code")
        if not confirmed and code is not None:
            raise TrialError("unconfirmed exit with code")
        return confirmed, code

    def _parse_buffer(self):
        if len(self._buffer) == 0:
            return "missing", None
        try:
            parsed = extract_summary(bytes(self._buffer), self._round)
        except ValueError:
            return "rejected", None
        return ("complete" if parsed["complete"] else "probe_failed"), parsed

    def _refresh_stop_from_buffer(self):
        if self._reading_stopped:
            return
        state, parsed = self._parse_buffer()
        if state in ("complete", "probe_failed"):
            self._reading_stopped = True
            self._stop_evidence = "client_terminal_summary:" + parsed["reason"]

    def request_probe_stop(self):
        """Send STOP_COMMAND at most once through an injected fake channel.

        Request acceptance/return or echo is not stop proof. Only an accepted
        terminal probe summary (or confirmed process exit before the deadline)
        proves reads stopped. A failed or slow channel is never retried.
        """
        if self._finished:
            raise TrialError("already finished")
        now = self._now()
        if self._expire_if_due(now):
            self._add_issue("deadline_expired")
            return False
        self._refresh_stop_from_buffer()
        if self._reading_stopped or self._stop_requested:
            return False
        if self._stop_channel is None:
            self._add_issue("stop_channel_unavailable")
            return False
        self._stop_requested = True
        self._stop_request_count = 1
        self._stop_request_offset_ns = now - self._start_ns
        sent = False
        try:
            self._stop_channel(STOP_COMMAND)
            sent = True
        except Exception:
            self._stop_request_error = True
            self._add_issue("console_stop_error")
        # The channel call consumes the same single fixed budget.
        try:
            after = self._now()
        except Exception:
            self._add_issue("clock_error")
            return sent
        if self._expire_if_due(after):
            self._add_issue("deadline_expired")
        return sent

    def finish(self):
        """Close once: parse accepted output, request quit once, summarize."""
        if self._finished:
            return dict(self._result)
        now = self._now()
        self._expire_if_due(now)
        self._accepting = False
        if len(self._buffer) == 0:
            self._summary_state = "missing"
            self._add_issue("missing_output")
        else:
            try:
                parsed = extract_summary(bytes(self._buffer), self._round)
            except ValueError as exc:
                self._summary_state = "rejected"
                self._add_issue(self._classify_error(exc))
            else:
                self._summary = parsed
                self._summary_state = "complete" if parsed["complete"] else "probe_failed"
        if self._summary_state in ("complete", "probe_failed"):
            self._reading_stopped = True
            if self._stop_evidence is None:
                self._stop_evidence = "client_terminal_summary:" + self._summary["reason"]

        try:
            confirmed, code = self._poll_exit()
        except Exception:
            self._add_issue("exit_poll_error")
            confirmed, code = False, None
        if confirmed or "exit_poll_error" in self._issues:
            self._cleanup_requests = 0
        else:
            self._cleanup_requests = 1
            try:
                self._process.request_console_quit()
            except Exception:
                self._add_issue("console_quit_error")
            try:
                confirmed, code = self._poll_exit()
            except Exception:
                self._add_issue("exit_poll_error")
                confirmed, code = False, None
        # Parsing and shutdown consume the same budget as preparation.
        try:
            now = self._now()
        except Exception:
            # Never issue a second quit if the clock fails after the first.
            now = None
            self._add_issue("clock_error")
        if now is not None:
            self._expire_if_due(now)
        if self.expired:
            self._add_issue("deadline_expired")

        exit_confirmed = bool(confirmed)
        exit_code = code if confirmed else None
        if (not self._reading_stopped and exit_confirmed
                and now is not None and now < self.deadline_ns):
            self._reading_stopped = True
            self._stop_evidence = "process_exit_before_deadline"
        manual = False
        risks = []
        if not exit_confirmed:
            self._add_issue("exit_unconfirmed")
        if not self._reading_stopped:
            self._add_issue("probe_stop_unconfirmed")
            risks.append("probe_stop_unconfirmed")
            manual = True
        if not exit_confirmed:
            outcome = "manual_unconfirmed_exit"
            manual = True
        elif exit_code != 0:
            self._add_issue("exit_nonzero")
            outcome = "manual_nonzero_exit"
            manual = True
        elif now is None:
            outcome = "clock_error"
            manual = True
        elif self.expired or self.late_rejected_chunks:
            outcome = "deadline_exceeded"
        elif self._summary_state == "rejected":
            outcome = "invalid_output"
        elif self._summary_state == "missing":
            outcome = "missing_output"
        elif self._summary_state == "probe_failed":
            outcome = "probe_failed"
        elif self._summary_state == "complete":
            outcome = "success"
        else:
            outcome = "invalid_output"
        result = {
            "outcome": outcome,
            "summary_state": self._summary_state,
            "summary": dict(self._summary) if self._summary is not None else None,
            "success": outcome == "success",
            "manual_required": manual,
            "risks": risks,
            "issues": list(self._issues),
            "accepted_chunks": self.accepted_chunks,
            "accepted_bytes": self.accepted_bytes,
            "late_rejected_chunks": self.late_rejected_chunks,
            "late_rejected_bytes": self.late_rejected_bytes,
            "cleanup_requests": self._cleanup_requests,
            "stop_request_sent": self._stop_requested,
            "stop_request_count": self._stop_request_count,
            "stop_request_offset_ns": self._stop_request_offset_ns,
            "stop_request_error": self._stop_request_error,
            "stop_command": STOP_COMMAND if self._stop_requested else None,
            "reading_stopped_confirmed": self._reading_stopped,
            "reading_stop_evidence": self._stop_evidence,
            "exit_confirmed": exit_confirmed,
            "exit_code": exit_code,
            "probe_stop_unconfirmed": not self._reading_stopped,
            "process_exit_unconfirmed": not exit_confirmed,
            "expired": self.expired,
            "deadline_relative_ns": DURATION_NS,
            "elapsed_ns": None if now is None else now - self._start_ns,
            "stage_offsets_ns": dict(self._stages),
            "feedback_250ms_guard_applied": False,
        }
        self._finished = True
        self._result = result
        return dict(result)


class FixtureRehearsal:
    """Temporary-fixture-only render, hash manifest, deploy and restore."""

    def __init__(self, fixture_root, round_id, template_dir=TEMPLATE_DIR):
        self.root = Path(fixture_root)
        if not isinstance(round_id, str) or not ROUND_RE.fullmatch(round_id):
            raise TrialError("invalid round id")
        self.round_id = round_id
        self.template_dir = Path(template_dir)
        self.target = self.root / TARGET_REL
        self.staging = self.root / STAGING_REL
        self.manifest_path = self.root / MANIFEST_NAME
        self._prepared = False
        self._expected_files = {}
        self._expected_dirs = set()
        self._manifest_bytes = None
        self._manifest = None

    @staticmethod
    def _ancestors(root, path):
        rel = path.relative_to(root)
        current = root
        result = []
        for part in rel.parts:
            current = current / part
            result.append(current)
        return result

    def _validate_fresh(self):
        if not self.root.exists() or _is_reparse(self.root) or not self.root.is_dir():
            raise TrialError("fixture root invalid")
        # Target and staging paths must be absent, with no link/reparse parents.
        for full, label in ((self.target, "target"), (self.staging, "staging")):
            chain = self._ancestors(self.root, full)
            for node in chain:
                if _exists_or_link(node):
                    if node == full:
                        raise TrialError(label + " already exists")
                    if _is_reparse(node) or node.is_symlink():
                        raise TrialError("link or reparse point in path")
                    if not node.is_dir():
                        raise TrialError("non-directory path component")
        for path in (self.manifest_path, self.root / "staging"):
            if _exists_or_link(path):
                raise TrialError("target workspace already exists")
        if any(self.root.iterdir()):
            raise TrialError("fixture root not fresh")

    def _load_template(self):
        try:
            manifest_bytes = (self.template_dir / "mod.json.txt").read_bytes()
            script_bytes = (self.template_dir / "pp_client_probe.gnut.txt").read_bytes()
            meta = json.loads(manifest_bytes.decode("utf-8"))
        except (OSError, UnicodeError, ValueError, RecursionError):
            raise TrialError("template unavailable or invalid")
        if not isinstance(meta, dict):
            raise TrialError("template manifest invalid")
        if (meta.get("Name") != "ProjectPilot.ClientObservation.Draft"
                or meta.get("Version") != "0.1.2"
                or "ConCommands" in meta or "ConVars" in meta):
            raise TrialError("template manifest invalid")
        scripts = meta.get("Scripts")
        if not isinstance(scripts, list) or len(scripts) != 1:
            raise TrialError("template manifest invalid")
        script = scripts[0]
        if (not isinstance(script, dict)
                or script.get("Path") != "pp_client_probe.gnut"
                or script.get("RunOn") != "CLIENT && MP && !LOBBY"
                or script.get("ClientCallback") != {
                    "After": "PP_ClientProbe_Init", "Destroy": "PP_ClientProbe_Destroy"}):
            raise TrialError("template manifest invalid")
        if script_bytes.count(b"__ROUND__") != 1 or b"PP_CLIENT_PROBE_V3 " not in script_bytes:
            raise TrialError("template placeholder invalid")
        rendered = script_bytes.replace(b"__ROUND__", self.round_id.encode("ascii"))
        return {"mod.json": manifest_bytes,
                "mod/scripts/vscripts/pp_client_probe.gnut": rendered}

    def _manifest_for(self, files):
        entries = {}
        for rel in sorted(files):
            data = files[rel]
            entries[rel] = {
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        self._manifest = {"version": 1, "files": entries}
        self._manifest_bytes = (
            json.dumps(self._manifest, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("ascii")

    def prepare(self):
        self._validate_fresh()
        rendered = self._load_template()
        self._manifest_for(rendered)
        try:
            # Stage first, exclusively; then target, exclusively.
            for base in (self.staging, self.target):
                for rel, data in rendered.items():
                    path = base / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as stream:
                        stream.write(data)
            with self.manifest_path.open("xb") as stream:
                stream.write(self._manifest_bytes)
        except OSError:
            raise TrialError("fixture write failed")
        self._expected_files = {}
        for base in (self.staging, self.target):
            for rel, data in rendered.items():
                path = base / rel
                self._expected_files[path] = data
        self._expected_files[self.manifest_path] = self._manifest_bytes
        self._expected_dirs = set()
        for base in (self.staging, self.target):
            for rel in rendered:
                path = base / rel
                for item in self._ancestors(self.root, path.parent):
                    self._expected_dirs.add(item)
            for item in self._ancestors(self.root, base):
                self._expected_dirs.add(item)
        self._prepared = True
        return {"files": dict(self._manifest["files"]),
                "staged_files": len(rendered), "target_files": len(rendered)}

    @staticmethod
    def _manual(reason, probe_unconfirmed=False, *, deleted=0, removed=0):
        risks = ["probe_stop_unconfirmed"] if probe_unconfirmed else []
        return {
            "status": "manual_preserve",
            "reason": reason,
            "manual_required": True,
            "residual": True,
            "files_deleted": deleted,
            "dirs_removed": removed,
            "probe_stop_unconfirmed": probe_unconfirmed,
            "risks": risks,
        }

    def _scan(self):
        files = set()
        dirs = set()
        bad = None
        stack = [self.root]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as iterator:
                    for entry in iterator:
                        path = Path(entry.path)
                        if _is_reparse(path) or path.is_symlink():
                            bad = "link_or_reparse"
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            dirs.add(path)
                            stack.append(path)
                        elif entry.is_file(follow_symlinks=False):
                            files.add(path)
                        else:
                            bad = "unexpected_content"
            except OSError:
                bad = "scan_error"
        return files, dirs, bad

    def restore(self, *, exit_confirmed, exit_code=None):
        if not self._prepared:
            raise TrialError("fixture not prepared")
        if type(exit_confirmed) is not bool:
            raise TrialError("invalid exit confirmation")
        if not exit_confirmed:
            return self._manual("exit_unconfirmed", probe_unconfirmed=True)
        if type(exit_code) is not int or exit_code != 0:
            return self._manual("exit_nonzero")
        if not self.root.exists() or _is_reparse(self.root) or not self.root.is_dir():
            return self._manual("fixture_invalid")
        files, dirs, bad = self._scan()
        if bad:
            return self._manual(bad)
        expected_files = set(self._expected_files)
        if files - expected_files:
            return self._manual("unexpected_content")
        if expected_files - files:
            return self._manual("content_modified")
        if dirs - self._expected_dirs:
            return self._manual("unexpected_content")
        for path, expected in self._expected_files.items():
            try:
                if path.lstat().st_nlink != 1:
                    return self._manual("link_or_reparse")
                actual = path.read_bytes()
            except OSError:
                return self._manual("content_modified")
            if _is_reparse(path) or path.is_symlink():
                return self._manual("link_or_reparse")
            if actual != expected:
                reason = "manifest_modified" if path == self.manifest_path else "content_modified"
                return self._manual(reason)
        # Exact verified scene: remove only known files, then empty known dirs.
        deleted = removed = 0
        try:
            for path in sorted(self._expected_files, key=lambda p: len(p.parts), reverse=True):
                path.unlink()
                deleted += 1
            for path in sorted(self._expected_dirs, key=lambda p: len(p.parts), reverse=True):
                path.rmdir()
                removed += 1
            residual = any(self.root.iterdir())
        except OSError:
            return self._manual("restore_error", deleted=deleted, removed=removed)
        if residual:
            return self._manual("residual_content", deleted=deleted, removed=removed)
        return {
            "status": "restored_zero_residual",
            "reason": "verified_and_removed",
            "manual_required": False,
            "residual": False,
            "files_deleted": len(self._expected_files),
            "dirs_removed": removed,
            "probe_stop_unconfirmed": False,
            "risks": [],
        }
