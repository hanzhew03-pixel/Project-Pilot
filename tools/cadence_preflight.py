"""Offline proposal for pre-connection evidence. No deployment, launch or OS queries.

The caller must use a new batch and clean marker location per run, keep the
original process handle open, and check it again after reading the other inputs.
A candidate is neither a successful handshake nor permission to connect.
"""
import re

from tools.cadence_probe import render
from tools.stage_jump_probe import SCRIPT

MARKER_NAME = "pp_cadence_init.txt"


def init_record(batch):
    if not re.fullmatch("[0-9a-f]{32}", batch):
        raise ValueError("invalid batch")
    return f"PP_INIT1 {batch} mp_angel_city END".encode("ascii")


def candidate_text(batch):
    """Render in memory only. The D-047 probe and staging command stay unchanged."""
    source = render(batch)[SCRIPT].decode("utf-8")
    hook = "    AddCallback_OnPlayerRespawned( PP_Cadence_Respawn )"
    if source.count(hook) != 1:
        raise ValueError("unexpected init callback")
    record = init_record(batch).decode("ascii")
    return source.replace(hook, hook + f'''
    if ( GetMapName() == "mp_angel_city" )
    {{
        try
        {{
            NSSaveFile( "{MARKER_NAME}", "{record}" )
        }}
        catch ( ex )
        {{
            file.used = true
        }}
    }}''')


class StartupEvidence:
    """One run only. Exit, timeout and conflicting evidence never recover.

    endpoints is a complete tuple of (owner PID, local address) for the target
    UDP port, not a filtered list of successes. None means unknown. A partial
    record may be visible while the write is in progress. Never infer atomicity.
    """
    def __init__(self, batch, pid, deadline_ns):
        if type(pid) is not int or pid <= 0 or type(deadline_ns) is not int or deadline_ns <= 0:
            raise ValueError("invalid launch evidence")
        self.expected = init_record(batch)
        self.pid = pid
        self.deadline_ns = deadline_ns
        self.last_ns = -1
        self.failure = None

    def check(self, *, now_ns, handle_alive, marker, endpoints):
        if self.failure:
            return self.failure
        if type(now_ns) is not int or now_ns < 0 or now_ns < self.last_ns:
            self.failure = "clock_error"
        elif now_ns >= self.deadline_ns:
            self.failure = "timeout"
        elif handle_alive is not True:
            self.failure = "process_not_confirmed"
        elif endpoints and endpoints != ((self.pid, "127.0.0.1"),):
            self.failure = "binding_conflict"
        elif marker is not None and (not isinstance(marker, bytes) or
                                     not self.expected.startswith(marker)):
            self.failure = "marker_mismatch"
        if self.failure:
            return self.failure
        self.last_ns = now_ns
        if marker == self.expected and endpoints == ((self.pid, "127.0.0.1"),):
            return "candidate"
        return "waiting"
