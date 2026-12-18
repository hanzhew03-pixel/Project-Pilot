import contextlib
import io
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import client_probe_state_summary as v3
from tools import client_probe_summary as v2

ROOT = Path(__file__).resolve().parents[1]
OLD_V1 = ROOT / "northstar" / "drafts" / "client_probe_0.1.0"
OLD_V2 = ROOT / "northstar" / "drafts" / "client_probe_0.1.1"
DRAFT_DIR = ROOT / "northstar" / "drafts" / "client_probe_0.1.2"
MODS = ROOT / "northstar" / "mods"
MANIFEST = DRAFT_DIR / "mod.json.txt"
SCRIPT = DRAFT_DIR / "pp_client_probe.gnut.txt"
ROUND = "0123456789abcdef0123456789abcdef"

ORDER = (
    "source", "reason", "saw_prematch", "saw_dropship", "saw_playing",
    "saw_detached", "wait_wakes", "wait_resets", "wait_stable",
    "formal_wakes", "formal_reads", "intervals", "positive_intervals",
    "zero_intervals", "pos_reads", "vel_reads", "grounded_reads",
    "time_reads", "grounded_true", "zero_run_max", "time_first",
    "time_last", "dt_min", "dt_max",
)
FLOAT_KEYS = {"time_first", "time_last", "dt_min", "dt_max"}
ALLOWED_METHODS = {
    "IsPlayer", "IsTitan", "GetPlayerClass", "GetOrigin", "GetVelocity",
    "IsOnGround", "GetParent",
}
ALLOWED_DIRECT = ALLOWED_METHODS | {
    "if", "while", "IsValid", "IsAlive", "GetLocalClientPlayer",
    "GetLocalViewPlayer", "GetMapName", "GetGameState", "IsDropship",
    "Length", "WaitFrame", "Time", "printt", "format",
    "PP_ClientProbe_Init", "PP_ClientProbe_Destroy", "PP_ClientProbe_Run",
    "PP_ClientProbe_Stop", "PP_ClientProbe_Emit", "PP_ClientProbe_WaitReady",
    "PP_ClientProbe_Formal",
}
FORBIDDEN = re.compile(
    r"ConCommand|ClientCommand|SendInput|GetInput|SetOrigin|SetVelocity|"
    r"NSSave|NSLoad|NSDelete|Remote_|GetPlayerArray|GetPlayerNet|"
    r"FrameCount|PlatformTime|IntervalPerTick|WaitEndFrame|SourceUpdate|"
    r"source_update|server_update|server_snapshot|SetPlayer|\.Set[A-Z]|"
    r"Signal\(|EndSignal\(|GetClassicMPMode|SetGameState|SetServerVar"
)


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def index(text, needle):
    assert needle in text, needle
    return text.index(needle)


def validate_manifest(meta):
    assert isinstance(meta, dict)
    assert set(meta) == {"Name", "Description", "Version", "LoadPriority", "Scripts"}
    assert meta.get("Name") == "ProjectPilot.ClientObservation.Draft"
    assert meta.get("Version") == "0.1.2"
    assert meta.get("LoadPriority") == 100
    assert "ConCommands" not in meta and "ConVars" not in meta
    assert "ServerCallback" not in json.dumps(meta)
    scripts = meta.get("Scripts")
    assert isinstance(scripts, list) and len(scripts) == 1
    script = scripts[0]
    assert set(script) == {"Path", "RunOn", "ClientCallback"}
    assert script.get("Path") == "pp_client_probe.gnut"
    assert script.get("RunOn") == "CLIENT && MP && !LOBBY"
    callback = script.get("ClientCallback")
    assert isinstance(callback, dict) and set(callback) == {"After", "Destroy"}
    assert callback["After"] == "PP_ClientProbe_Init"
    assert callback["Destroy"] == "PP_ClientProbe_Destroy"


def validate_script(text):
    assert text.count("{") == text.count("}")
    assert text.count("__ROUND__") == 1
    assert not FORBIDDEN.search(text), FORBIDDEN.search(text).group(0)
    for forbidden in ("0.25", "12.0", "22.0"):
        assert forbidden not in text, forbidden
    assert "Hz" not in text and "hz" not in text
    code = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', " ", text, flags=re.S)
    for forbidden in ("wait ", "wait\t", "while ( true )"):
        assert forbidden not in code, forbidden
    direct = set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", code))
    assert direct <= ALLOWED_DIRECT, direct - ALLOWED_DIRECT
    methods = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(", code))
    assert methods <= ALLOWED_METHODS, methods - ALLOWED_METHODS
    for line in (
        'const string PP_CP_PREFIX = "PP_CLIENT_PROBE_V3 __ROUND__ "',
        "const int PP_CP_TARGET_READS = 201",
        "const int PP_CP_STABLE_READS = 32",
        "const int PP_CP_WAIT_WAKES_MAX = 4096",
        "const int PP_CP_FORMAL_WAKES_MAX = 512",
        "const int PP_CP_STALL_ZERO_LIMIT = 8",
        "const float PP_CP_MOVE_SPEED = 1.0",
        "const float PP_CP_MOVE_DIST = 0.2",
    ):
        assert line in text, line
    assert code.count("WaitFrame()") == 2
    assert code.count("Time()") == 1
    assert code.count("printt(") == 1
    assert code.count("format(") == 1
    assert text.count("thread PP_ClientProbe_Run()") == 1
    assert text.count("file.emitted = true") == 1
    assert text.count("file.active = false") == 1
    assert text.count("file.active = true") == 1
    assert text.count("formalReads = 0") == 1
    assert text.count("file.waitWakes += 1") == 1
    assert text.count("file.formalWakes += 1") == 1
    assert text.count("file.formalReads += 1") == 1
    assert text.count("file.posReads += 1") == 1
    assert text.count("file.velReads += 1") == 1
    assert text.count("file.groundedReads += 1") == 1
    assert text.count("file.timeReads += 1") == 1
    assert text.count("file.groundedTrue += 1") == 1
    assert text.count("file.sawDropship = true") == 1
    assert text.count("file.sawDetached = true") == 1
    assert text.count("file.sawPrematch = true") == 1
    assert text.count("file.sawPlaying = true") == 1
    reasons = set(re.findall(r'PP_ClientProbe_Stop\( "([a-z_]+)" \)', text))
    assert reasons == v3.REASONS, reasons ^ v3.REASONS

    fmt_match = re.search(r'PP_CP_PREFIX \+ "((?:\\.|[^"\\])*)"', text)
    assert fmt_match is not None
    fmt = fmt_match.group(1).lower()
    for forbidden in ("hz", "rate=", "source_update", "server_"):
        assert forbidden not in fmt, forbidden

    flat = compact(text)
    assert (
        "void function PP_ClientProbe_Init() { if ( file.active || file.emitted ) return "
        "file.active = true thread PP_ClientProbe_Run() }"
    ) in flat
    assert (
        "void function PP_ClientProbe_Destroy() { PP_ClientProbe_Stop( \"destroyed\" ) }"
    ) in flat
    assert (
        "void function PP_ClientProbe_Stop( string reason ) { if ( file.emitted ) return "
        "file.emitted = true file.active = false PP_ClientProbe_Emit( reason ) }"
    ) in flat
    assert (
        "void function PP_ClientProbe_Run() { if ( !PP_ClientProbe_WaitReady() ) return "
        "if ( !file.active || file.emitted ) return PP_ClientProbe_Formal() }"
    ) in flat

    wait = flat.split("bool function PP_ClientProbe_WaitReady()", 1)[1].split(
        "void function PP_ClientProbe_Formal()", 1)[0]
    formal = flat.split("void function PP_ClientProbe_Formal()", 1)[1].split(
        "void function PP_ClientProbe_Run()", 1)[0]

    # Wait guard order and independent budget.
    assert "while ( file.active && !file.emitted )" in wait
    assert index(wait, "WaitFrame()") < index(wait, "file.waitWakes += 1")
    assert index(wait, "file.waitWakes += 1") < index(wait, "if ( file.waitWakes > PP_CP_WAIT_WAKES_MAX )")
    assert 'PP_ClientProbe_Stop( "wait_budget" )' in wait
    assert index(wait, "GetMapName() != \"mp_angel_city\"") < index(wait, "int state = GetGameState()")
    assert 'if ( GetMapName() != "mp_angel_city" ) { PP_ClientProbe_Stop( "map_mismatch" ) return false }' in wait
    assert "int state = GetGameState()" in wait
    assert index(wait, 'if ( state == eGameState.Prematch )') < index(wait, 'else if ( state == eGameState.Playing )')
    assert 'if ( file.sawPlaying ) { PP_ClientProbe_Stop( "reentered_prematch" ) return false }' in wait
    assert "file.sawPrematch = true" in wait
    assert 'if ( !file.sawPrematch ) { PP_ClientProbe_Stop( "prematch_missing" ) return false }' in wait
    assert 'if ( !file.sawDropship ) { PP_ClientProbe_Stop( "dropship_not_seen" ) return false }' in wait
    assert "file.sawPlaying = true" in wait
    assert 'if ( state == eGameState.WaitingForPlayers || state == eGameState.PickLoadout )' in wait
    assert 'if ( file.sawPrematch || file.sawPlaying ) { PP_ClientProbe_Stop( "state_regressed" ) return false }' in wait
    assert 'PP_ClientProbe_Stop( "unknown_state" )' in wait
    assert index(wait, "int state = GetGameState()") < index(wait, "entity player = GetLocalClientPlayer()")
    assert index(wait, "entity player = GetLocalClientPlayer()") < index(wait, "entity prematchParent = player.GetParent()")
    assert index(wait, "entity prematchParent = player.GetParent()") < index(wait, "if ( !IsValid( prematchParent ) )")
    assert index(wait, "if ( !IsValid( prematchParent ) )") < index(wait, "if ( IsDropship( prematchParent ) )")
    assert compact(
        'if ( prematchParent != null ) { if ( !IsValid( prematchParent ) ) '
        '{ PP_ClientProbe_Stop( "parent_invalid" ) return false } '
        'if ( IsDropship( prematchParent ) ) { file.onboardPlayer = player file.sawDropship = true } }'
    ) in wait
    assert index(wait, "entity playingParent = player.GetParent()") < index(wait, "if ( !IsValid( playingParent ) )")
    assert index(wait, "if ( !IsValid( playingParent ) )") < index(wait, "if ( IsDropship( playingParent ) )")
    assert 'if ( !IsValid( playingParent ) ) { PP_ClientProbe_Stop( "parent_invalid" ) return false }' in wait
    assert 'if ( file.sawDetached ) { PP_ClientProbe_Stop( "reboarded" ) return false }' in wait
    assert index(wait, 'if ( file.sawDetached )') < index(wait, 'PP_ClientProbe_Stop( "reboarded" )')
    assert 'PP_ClientProbe_Stop( "state_regressed" ) return false } continue }' in wait
    assert 'if ( file.sawDropship && ( !IsValid( file.onboardPlayer ) || player != file.onboardPlayer ) ) { PP_ClientProbe_Stop( "opening_identity_changed" ) return false }' in wait
    # The detach flag and stable counter follow all parent checks.
    detach_pos = wait.rfind("if ( !file.sawDetached ) file.sawDetached = true")
    assert detach_pos > wait.rfind("if ( IsDropship( playingParent ) )")
    stable_inc = wait.rfind("file.waitStable += 1")
    assert detach_pos < stable_inc
    assert "if ( file.waitStable >= PP_CP_STABLE_READS ) return true" in wait

    # Formal phase checks, independent bound, and fail-stop order.
    assert "while ( file.active && !file.emitted )" in formal
    assert index(formal, "WaitFrame()") < index(formal, "file.formalWakes += 1")
    assert index(formal, "file.formalWakes += 1") < index(formal, "if ( file.formalWakes > PP_CP_FORMAL_WAKES_MAX )")
    assert 'PP_ClientProbe_Stop( "formal_budget" )' in formal
    assert 'if ( GetMapName() != "mp_angel_city" ) { PP_ClientProbe_Stop( "map_changed" ) return }' in formal
    assert "int state = GetGameState()" in formal
    assert 'if ( state != eGameState.Playing ) { if ( state == eGameState.Prematch ) PP_ClientProbe_Stop( "reentered_prematch" ) else PP_ClientProbe_Stop( "left_playing" ) return }' in formal
    assert "if ( !IsValid( player ) ) { PP_ClientProbe_Stop( \"entity_invalid\" ) return }" in formal
    assert 'if ( player != file.anchorPlayer ) { PP_ClientProbe_Stop( "identity_changed" ) return }' in formal
    assert 'PP_ClientProbe_Stop( "context_changed" )' in formal
    assert 'PP_ClientProbe_Stop( "parent_invalid" )' in formal
    assert 'PP_ClientProbe_Stop( "reboarded" )' in formal
    assert compact(
        "if ( formalParent != null ) { if ( !IsValid( formalParent ) ) "
        "{ PP_ClientProbe_Stop( \"parent_invalid\" ) return } "
        "if ( IsDropship( formalParent ) ) { PP_ClientProbe_Stop( \"reboarded\" ) return } }"
    ) in formal
    assert 'if ( file.formalReads > 0 && now < file.timeLast ) { PP_ClientProbe_Stop( "clock_rollback" ) return }' in formal
    assert index(formal, 'PP_ClientProbe_Stop( "clock_rollback" )') < index(formal, "file.formalReads += 1")
    assert index(formal, "file.formalReads += 1") < index(formal, "file.posReads += 1")
    assert index(formal, "file.groundedTrue += 1") < index(formal, "if ( file.formalReads == 1 )")
    assert "file.intervals += 1" in formal
    assert "file.zeroIntervals += 1" in formal and "file.positiveIntervals += 1" in formal
    assert "if ( file.zeroRun > file.zeroRunMax ) file.zeroRunMax = file.zeroRun" in formal
    assert 'if ( file.zeroRun >= PP_CP_STALL_ZERO_LIMIT ) { PP_ClientProbe_Stop( "clock_stalled" ) return }' in formal
    assert index(formal, "PP_ClientProbe_Stop( \"clock_stalled\" )") < index(formal, "if ( file.formalReads >= PP_CP_TARGET_READS )")
    assert 'if ( file.formalReads >= PP_CP_TARGET_READS ) { PP_ClientProbe_Stop( "complete" ) return }' in formal


class ProbeModel:
    """Small offline reference of the V3 draft's counters and gates."""

    def __init__(self):
        self.active = True
        self.emitted = False
        self.reason = None
        self.anchor = None
        self.anchor_pos = (0.0, 0.0, 0.0)
        self.saw_prematch = self.saw_dropship = False
        self.onboard = None
        self.saw_playing = self.saw_detached = False
        self.wait_wakes = self.wait_resets = self.wait_stable = 0
        self.formal_wakes = self.formal_reads = 0
        self.intervals = self.positive = self.zero = 0
        self.pos_reads = self.vel_reads = self.grounded_reads = 0
        self.time_reads = self.grounded_true = 0
        self.zero_run = self.zero_max = 0
        self.first = self.last = self.dt_min = self.dt_max = 0.0

    def stop(self, reason):
        if not self.emitted:
            self.emitted = True
            self.active = False
            self.reason = reason

    @staticmethod
    def pilot_ok(pl):
        return bool(pl and pl.get("valid", True) and pl.get("player", True)
                    and not pl.get("titan", False) and pl.get("pclass", "pilot") == "pilot"
                    and pl.get("alive", True) and pl.get("view_same", True))

    def wait_ready(self, events):
        for ev in events:
            if not self.active or self.emitted:
                return False
            self.wait_wakes += 1
            if self.wait_wakes > v3.WAIT_WAKES_MAX:
                self.stop("wait_budget")
                return False
            if ev.get("map", "mp_angel_city") != "mp_angel_city":
                self.stop("map_mismatch")
                return False
            state = ev["state"]
            if state == "Prematch":
                if self.saw_playing:
                    self.stop("reentered_prematch")
                    return False
                self.saw_prematch = True
            elif state == "Playing":
                if not self.saw_playing:
                    if not self.saw_prematch:
                        self.stop("prematch_missing")
                        return False
                    if not self.saw_dropship:
                        self.stop("dropship_not_seen")
                        return False
                    self.saw_playing = True
            elif state in ("WaitingForPlayers", "PickLoadout"):
                if self.saw_prematch or self.saw_playing:
                    self.stop("state_regressed")
                    return False
                continue
            else:
                self.stop("unknown_state")
                return False
            pl = ev.get("player")
            if self.saw_dropship and (not pl or not pl["valid"] or pl["id"] != self.onboard):
                self.stop("opening_identity_changed")
                return False
            if not self.pilot_ok(pl):
                if self.wait_stable > 0 or self.anchor is not None:
                    self.wait_resets += 1
                self.wait_stable = 0
                self.anchor = None
                continue
            if state == "Prematch":
                par = ev.get("parent")
                if par is not None:
                    if not par.get("valid", True):
                        self.stop("parent_invalid")
                        return False
                    if par.get("dropship", False):
                        self.onboard = pl["id"]
                        self.saw_dropship = True
                if self.wait_stable > 0 or self.anchor is not None:
                    self.wait_resets += 1
                self.wait_stable = 0
                self.anchor = None
                continue
            par = ev.get("parent")
            if par is not None:
                if not par.get("valid", True):
                    self.stop("parent_invalid")
                    return False
                if par.get("dropship", False):
                    if self.saw_detached:
                        self.stop("reboarded")
                        return False
                    if self.wait_stable > 0 or self.anchor is not None:
                        self.wait_resets += 1
                    self.wait_stable = 0
                    self.anchor = None
                    continue
            if not self.saw_detached:
                self.saw_detached = True
            if self.anchor != pl.get("id", 1):
                if self.wait_stable > 0 or self.anchor is not None:
                    self.wait_resets += 1
                self.anchor = pl.get("id", 1)
                self.anchor_pos = tuple(pl.get("pos", (0, 0, 0)))
                self.wait_stable = 0
            pos = tuple(pl.get("pos", (0, 0, 0)))
            vel = tuple(pl.get("vel", (0, 0, 0)))
            drift = math.dist(pos, self.anchor_pos)
            if (not pl.get("grounded", True) or math.sqrt(sum(v * v for v in vel)) >= 1.0
                    or drift > 0.2):
                if self.wait_stable > 0:
                    self.wait_resets += 1
                self.wait_stable = 0
                self.anchor_pos = pos
                continue
            self.wait_stable += 1
            if self.wait_stable >= v3.STABLE_READS:
                return True
        return False

    def formal_run(self, events):
        for ev in events:
            if not self.active or self.emitted:
                return
            self.formal_wakes += 1
            if self.formal_wakes > v3.FORMAL_WAKES_MAX:
                self.stop("formal_budget")
                return
            if ev.get("map", "mp_angel_city") != "mp_angel_city":
                self.stop("map_changed")
                return
            if ev["state"] != "Playing":
                self.stop("reentered_prematch" if ev["state"] == "Prematch" else "left_playing")
                return
            pl = ev.get("player")
            if not pl or not pl.get("valid", True):
                self.stop("entity_invalid")
                return
            if pl.get("id", 1) != self.anchor:
                self.stop("identity_changed")
                return
            if not self.pilot_ok(pl):
                self.stop("context_changed")
                return
            par = ev.get("parent")
            if par is not None:
                if not par.get("valid", True):
                    self.stop("parent_invalid")
                    return
                if par.get("dropship", False):
                    self.stop("reboarded")
                    return
            pos = tuple(pl.get("pos", (0, 0, 0)))
            vel = tuple(pl.get("vel", (0, 0, 0)))
            if (not pl.get("grounded", True) or math.sqrt(sum(v * v for v in vel)) >= 1.0
                    or math.dist(pos, self.anchor_pos) > 0.2):
                self.stop("movement")
                return
            now = float(pl.get("time", 0.0))
            if self.formal_reads > 0 and now < self.last:
                self.stop("clock_rollback")
                return
            self.formal_reads += 1
            self.pos_reads += 1
            self.vel_reads += 1
            self.grounded_reads += 1
            self.time_reads += 1
            self.grounded_true += 1
            if self.formal_reads == 1:
                self.first = self.last = now
            else:
                dt = now - self.last
                self.intervals += 1
                if dt == 0.0:
                    self.zero += 1
                    self.zero_run += 1
                    self.zero_max = max(self.zero_max, self.zero_run)
                else:
                    self.positive += 1
                    self.zero_run = 0
                if self.intervals == 1:
                    self.dt_min = self.dt_max = dt
                else:
                    self.dt_min = min(self.dt_min, dt)
                    self.dt_max = max(self.dt_max, dt)
                self.last = now
                if self.zero_run >= v3.STALL_ZERO_LIMIT:
                    self.stop("clock_stalled")
                    return
            if self.formal_reads >= v3.TARGET_READS:
                self.stop("complete")
                return

    def fields(self):
        if self.reason is None:
            raise AssertionError("incomplete simulation")
        return dict(
            source="client", reason=self.reason,
            saw_prematch=int(self.saw_prematch), saw_dropship=int(self.saw_dropship),
            saw_playing=int(self.saw_playing), saw_detached=int(self.saw_detached),
            wait_wakes=self.wait_wakes, wait_resets=self.wait_resets,
            wait_stable=self.wait_stable, formal_wakes=self.formal_wakes,
            formal_reads=self.formal_reads, intervals=self.intervals,
            positive_intervals=self.positive, zero_intervals=self.zero,
            pos_reads=self.pos_reads, vel_reads=self.vel_reads,
            grounded_reads=self.grounded_reads, time_reads=self.time_reads,
            grounded_true=self.grounded_true, zero_run_max=self.zero_max,
            time_first=self.first, time_last=self.last,
            dt_min=self.dt_min, dt_max=self.dt_max,
        )


def run_model(wait_events, formal_events=()):
    model = ProbeModel()
    ready = model.wait_ready(wait_events)
    if ready:
        model.formal_run(formal_events)
    return make_line(**model.fields())


def pilot(entity=1, *, grounded=True, pos=(0.0, 0.0, 0.0), vel=(0.0, 0.0, 0.0),
          time=0.0, **extra):
    value = dict(id=entity, valid=True, player=True, titan=False, pclass="pilot",
                 alive=True, view_same=True, grounded=grounded, pos=pos, vel=vel,
                 time=time)
    value.update(extra)
    return value


def dropship(valid=True, is_ship=True):
    return dict(valid=valid, dropship=is_ship)


def wake(state="Prematch", *, player=None, parent=None, map_name="mp_angel_city"):
    return dict(state=state, map=map_name, player=player, parent=parent)


def formal_wakes(count, *, start_time=1.0, step=0.05, entity=1):
    return [
        wake("Playing", player=pilot(entity, time=start_time + i * step), parent=None)
        for i in range(count)
    ]


def valid_fields(**overrides):
    values = dict(
        source="client", reason="complete",
        saw_prematch=1, saw_dropship=1, saw_playing=1, saw_detached=1,
        wait_wakes=40, wait_resets=2, wait_stable=32,
        formal_wakes=201, formal_reads=201, intervals=200,
        positive_intervals=198, zero_intervals=2,
        pos_reads=201, vel_reads=201, grounded_reads=201, time_reads=201,
        grounded_true=201, zero_run_max=1,
        time_first=1.0, time_last=20.8, dt_min=0.0, dt_max=0.1,
    )
    values.update(overrides)
    return values


def make_line(round_id=ROUND, **overrides):
    values = valid_fields(**overrides)
    tokens = ["PP_CLIENT_PROBE_V3", round_id]
    for key in ORDER:
        value = values[key]
        if key in FLOAT_KEYS:
            tokens.append(f"{key}={float(value):.6f}")
        else:
            tokens.append(f"{key}={value}")
    return " ".join(tokens) + "\n"


def partial(reason, reads, *, wakes=None, zero=0, zero_max=0, **extra):
    intervals = max(reads - 1, 0)
    positive = intervals - zero
    if reads == 0:
        tf = tl = dt_min = dt_max = 0.0
    elif reads == 1:
        tf = tl = 1.0
        dt_min = dt_max = 0.0
    else:
        tf = 1.0
        tl = tf if zero == intervals else tf + 0.1 * positive
        dt_min = 0.0 if zero > 0 else 0.1
        dt_max = 0.0 if zero == intervals else 0.1
    fields = dict(
        reason=reason, saw_prematch=1, saw_dropship=1, saw_playing=1,
        saw_detached=1, wait_wakes=40, wait_resets=2, wait_stable=32,
        formal_wakes=reads if wakes is None else wakes,
        formal_reads=reads, intervals=intervals,
        positive_intervals=positive, zero_intervals=zero,
        pos_reads=reads, vel_reads=reads, grounded_reads=reads,
        time_reads=reads, grounded_true=reads, zero_run_max=zero_max,
        time_first=tf, time_last=tl, dt_min=dt_min, dt_max=dt_max,
    )
    fields.update(extra)
    return make_line(**fields)


class ClientProbeStateRevisionTests(unittest.TestCase):
    def load(self):
        return (json.loads(MANIFEST.read_text(encoding="utf-8")),
                SCRIPT.read_text(encoding="utf-8"))

    def test_old_drafts_preserved_and_v3_is_text_only(self):
        self.assertEqual(sorted(p.name for p in OLD_V1.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        self.assertEqual(json.loads((OLD_V1 / "mod.json.txt").read_text(encoding="utf-8"))["Version"],
                         "0.1.0")
        self.assertIn("PP_CLIENT_PROBE_V1", (OLD_V1 / "pp_client_probe.gnut.txt").read_text(encoding="utf-8"))
        self.assertEqual(sorted(p.name for p in OLD_V2.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        self.assertEqual(json.loads((OLD_V2 / "mod.json.txt").read_text(encoding="utf-8"))["Version"],
                         "0.1.1")
        self.assertIn("PP_CLIENT_PROBE_V2", (OLD_V2 / "pp_client_probe.gnut.txt").read_text(encoding="utf-8"))
        self.assertTrue(DRAFT_DIR.is_dir())
        self.assertFalse(DRAFT_DIR.resolve().is_relative_to(MODS.resolve()))
        self.assertEqual(sorted(p.name for p in DRAFT_DIR.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        self.assertFalse((DRAFT_DIR / "mod.json").exists())
        self.assertFalse((DRAFT_DIR / "mod").exists())
        meta, _ = self.load()
        validate_manifest(meta)

    def test_static_v3_gates_and_apis(self):
        _, text = self.load()
        validate_script(text)
        self.assertEqual(v3.TARGET_READS, 201)
        self.assertEqual(v3.STABLE_READS, 32)
        self.assertEqual(v3.WAIT_WAKES_MAX, 4096)
        self.assertEqual(v3.FORMAL_WAKES_MAX, 512)
        self.assertEqual(v3.STALL_ZERO_LIMIT, 8)

    def test_script_format_matches_parser_and_raw_only(self):
        _, text = self.load()
        self.assertEqual(text.count("__ROUND__"), 1)
        with self.assertRaises(ValueError):
            v3.parse_summary(make_line(round_id="__ROUND__"), "__ROUND__")
        fmt = re.search(r'PP_CP_PREFIX \+ "((?:\\.|[^"\\])*)"', text).group(1)
        values = valid_fields()
        args = tuple(
            int(values[key]) if key.startswith("saw_") else values[key]
            for key in ORDER if key != "source"
        )
        line = "PP_CLIENT_PROBE_V3 " + ROUND + " " + (fmt % args) + "\n"
        result = v3.parse_summary(line, ROUND)
        self.assertEqual(result["reason"], "complete")
        self.assertTrue(result["complete"])
        self.assertEqual((result["saw_prematch"], result["saw_dropship"],
                          result["saw_playing"], result["saw_detached"]), (1, 1, 1, 1))
        self.assertEqual((result["formal_reads"], result["intervals"],
                          result["zero_intervals"]), (201, 200, 2))
        self.assertEqual(result["time_last_raw"], 20.8)
        for key in result:
            self.assertNotIn("rate", key)
            self.assertNotIn("hz", key)
            self.assertNotIn("source_update", key)
        self.assertEqual(v3.parse_summary(line.replace("\n", "\r\n").encode("ascii"), ROUND), result)

    def test_v2_and_v3_reject_each_other_and_old_rounds(self):
        v3_line = make_line()
        v2_line = (
            "PP_CLIENT_PROBE_V2 " + ROUND + " source=client reason=complete "
            "wait_wakes=40 wait_resets=2 wait_stable=32 formal_wakes=201 "
            "formal_reads=201 intervals=200 positive_intervals=198 "
            "zero_intervals=2 pos_reads=201 vel_reads=201 grounded_reads=201 "
            "time_reads=201 grounded_true=201 zero_run_max=1 time_first=1.000000 "
            "time_last=20.800000 dt_min=0.000000 dt_max=0.100000\n"
        )
        self.assertTrue(v2.parse_summary(v2_line, ROUND)["complete"])
        with self.assertRaises(ValueError):
            v3.parse_summary(v2_line, ROUND)
        with self.assertRaises(ValueError):
            v2.parse_summary(v3_line, ROUND)
        for raw in (
            v3_line.replace(ROUND, "b" * 32),
            v3_line[:-1],
            v3_line + v3_line,
            v3_line + "\n",
            v3_line.replace("source=client", "source=server"),
            v3_line.replace("reason=complete", "reason=unknown"),
            v3_line.replace("time_last=20.800000", "time_last=nan"),
            v3_line.replace("time_last=20.800000", "time_last=-1.000000"),
            v3_line.replace("zero_intervals=2", "zero_intervals=2 zero_intervals=2"),
            v3_line.replace("reason=complete", "reason=complete extra=1"),
            b"\xff\xfe\n",
        ):
            with self.subTest(raw=raw if isinstance(raw, str) else repr(raw)), self.assertRaises(ValueError):
                v3.parse_summary(raw, ROUND)
        with self.assertRaises(ValueError):
            v3.parse_summary(v3_line, "not-a-round")

    def test_v3_rejects_flag_count_and_fake_success_conflicts(self):
        bad = [
            make_line(saw_prematch=0, saw_dropship=0, saw_playing=0, saw_detached=0),
            make_line(saw_dropship=0, saw_playing=0, saw_detached=0),
            make_line(saw_detached=0),
            make_line(saw_playing=0, saw_detached=1),
            make_line(wait_stable=31),
            make_line(wait_stable=0),
            make_line(wait_resets=41),
            make_line(wait_wakes=4097),
            make_line(formal_wakes=200),
            make_line(formal_wakes=513),
            make_line(formal_reads=200, formal_wakes=200, intervals=199,
                      positive_intervals=197, zero_intervals=2,
                      pos_reads=200, vel_reads=200, grounded_reads=200,
                      time_reads=200, grounded_true=200, time_last=20.6, dt_max=0.1),
            make_line(formal_reads=201, formal_wakes=201, intervals=199),
            make_line(positive_intervals=199, zero_intervals=2),
            make_line(pos_reads=200),
            make_line(vel_reads=200),
            make_line(grounded_reads=200),
            make_line(time_reads=200),
            make_line(grounded_true=200),
            make_line(zero_run_max=0),
            make_line(zero_intervals=8, positive_intervals=192, zero_run_max=8),
            make_line(zero_intervals=0, positive_intervals=200, zero_run_max=1,
                      dt_min=0.1),
            partial("clock_stalled", 9, zero=7, zero_max=7, wakes=9),
            partial("clock_stalled", 8, zero=7, zero_max=7, wakes=8),
            partial("clock_stalled", 9, zero=8, zero_max=8, wakes=10),
            partial("movement", 201, wakes=201),
            partial("clock_rollback", 0, wakes=1, wait_stable=32),
            partial("left_playing", 0, wakes=0),
            partial("complete", 201, wakes=201, saw_prematch=0, saw_dropship=0,
                    saw_playing=0, saw_detached=0),
        ]
        for line in bad:
            with self.subTest(line=line[:110]), self.assertRaises(ValueError):
                v3.parse_summary(line, ROUND)
        wait_bad = [
            make_line(reason="wait_budget", saw_prematch=0, saw_dropship=0,
                      saw_playing=0, saw_detached=0, wait_wakes=4096,
                      wait_stable=0, wait_resets=0, formal_wakes=0,
                      formal_reads=0, intervals=0, positive_intervals=0,
                      zero_intervals=0, pos_reads=0, vel_reads=0,
                      grounded_reads=0, time_reads=0, grounded_true=0,
                      zero_run_max=0, time_first=0.0, time_last=0.0,
                      dt_min=0.0, dt_max=0.0),
            make_line(reason="prematch_missing", saw_prematch=1, saw_dropship=1,
                      saw_playing=1, saw_detached=1, wait_stable=32),
            make_line(reason="dropship_not_seen", saw_prematch=1, saw_dropship=1,
                      saw_playing=0, saw_detached=0, wait_stable=32),
            make_line(reason="state_regressed", saw_prematch=0, saw_dropship=0,
                      saw_playing=0, saw_detached=0, wait_stable=32),
            make_line(reason="reentered_prematch", saw_prematch=1, saw_dropship=1,
                      saw_playing=0, saw_detached=0, wait_stable=32),
            make_line(reason="reboarded", saw_prematch=1, saw_dropship=1,
                      saw_playing=1, saw_detached=0, wait_stable=32),
            make_line(reason="parent_invalid", saw_prematch=0, saw_dropship=0,
                      saw_playing=0, saw_detached=0, wait_stable=32),
            make_line(reason="wait_budget", saw_prematch=0, saw_dropship=0,
                      saw_playing=0, saw_detached=0, wait_wakes=4097,
                      wait_stable=32, wait_resets=0, formal_wakes=0,
                      formal_reads=0, intervals=0, positive_intervals=0,
                      zero_intervals=0, pos_reads=0, vel_reads=0,
                      grounded_reads=0, time_reads=0, grounded_true=0,
                      zero_run_max=0, time_first=0.0, time_last=0.0,
                      dt_min=0.0, dt_max=0.0),
        ]
        for line in wait_bad:
            with self.subTest(wait=line[:110]), self.assertRaises(ValueError):
                v3.parse_summary(line, ROUND)

    def test_v3_span_and_extrema_checks(self):
        # Corrected raw span: 198 positive intervals * <=0.1 = 19.8, end 20.8.
        self.assertTrue(v3.parse_summary(make_line(), ROUND)["complete"])
        bad = [
            make_line(time_last=21.0),
            make_line(time_last=1.0),
            make_line(dt_max=0.0),
            make_line(dt_max=21.0),
            make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                      dt_min=0.1, dt_max=0.11, time_last=21.0),
            make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                      dt_min=0.09, dt_max=0.1, time_last=21.0),
            partial("destroyed", 2, dt_min=0.09, dt_max=0.1),
            partial("clock_stalled", 9, zero=8, zero_max=8, time_last=1.1),
            partial("clock_stalled", 9, zero=8, zero_max=8, dt_max=0.1),
        ]
        for line in bad:
            with self.assertRaises(ValueError):
                v3.parse_summary(line, ROUND)
        rounded = make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                            dt_min=1 / 60, dt_max=1 / 60, time_last=1 + 200 / 60)
        self.assertTrue(v3.parse_summary(rounded, ROUND)["complete"])
        bounded = make_line(positive_intervals=25, zero_intervals=175, zero_run_max=7,
                            time_last=3.5)
        self.assertTrue(v3.parse_summary(bounded, ROUND)["complete"])

    def test_v3_accepts_valid_failures_and_zero_split(self):
        cases = [
            partial("map_mismatch", 0, wakes=0, saw_prematch=0, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=1, wait_resets=0,
                    wait_stable=0, time_first=0.0, time_last=0.0),
            partial("prematch_missing", 0, wakes=0, saw_prematch=0, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=1, wait_resets=0,
                    wait_stable=0),
            partial("dropship_not_seen", 0, wakes=0, saw_prematch=1, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=5, wait_resets=0,
                    wait_stable=0),
            partial("state_regressed", 0, wakes=0, saw_prematch=1, saw_dropship=1,
                    saw_playing=0, saw_detached=0, wait_wakes=5, wait_resets=0,
                    wait_stable=0),
            partial("unknown_state", 0, wakes=0, saw_prematch=0, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=1, wait_resets=0,
                    wait_stable=0),
            partial("parent_invalid", 0, wakes=0, saw_prematch=1, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=2, wait_resets=0,
                    wait_stable=0),
            partial("reentered_prematch", 4, wakes=5, saw_prematch=1, saw_dropship=1,
                    saw_playing=1, saw_detached=1, wait_stable=32),
            partial("reboarded", 4, wakes=5, saw_prematch=1, saw_dropship=1,
                    saw_playing=1, saw_detached=1),
            partial("destroyed", 0, wakes=0, saw_prematch=0, saw_dropship=0,
                    saw_playing=0, saw_detached=0, wait_wakes=5, wait_resets=0,
                    wait_stable=0),
            partial("destroyed", 9, wakes=9, zero=1, zero_max=1),
            partial("map_changed", 4, wakes=5),
            partial("left_playing", 4, wakes=5),
            partial("entity_invalid", 4, wakes=5),
            partial("identity_changed", 4, wakes=5),
            partial("context_changed", 4, wakes=5),
            partial("movement", 4, wakes=5),
            partial("clock_rollback", 1, wakes=2),
            partial("clock_stalled", 9, wakes=9, zero=8, zero_max=8),
            partial("formal_budget", 200, wakes=513),
        ]
        for line in cases:
            with self.subTest(line=line[:120]):
                result = v3.parse_summary(line, ROUND)
                self.assertFalse(result["complete"])
                self.assertNotEqual(result["reason"], "complete")
                self.assertEqual(result["intervals"], max(result["formal_reads"] - 1, 0))
                self.assertEqual(result["positive_intervals"] + result["zero_intervals"],
                                 result["intervals"])
                for key in result:
                    self.assertNotIn("rate", key)
                    self.assertNotIn("hz", key)
                    self.assertNotIn("source_update", key)
        stalled = v3.parse_summary(partial("clock_stalled", 9, wakes=9, zero=8, zero_max=8), ROUND)
        self.assertEqual((stalled["formal_reads"], stalled["intervals"],
                          stalled["zero_intervals"], stalled["positive_intervals"],
                          stalled["zero_run_max"]), (9, 8, 8, 0, 8))
        wait = v3.parse_summary(
            partial("wait_budget", 0, wakes=0, saw_prematch=1, saw_dropship=1,
                    saw_playing=0, saw_detached=0, wait_wakes=4097,
                    wait_resets=10, wait_stable=0), ROUND)
        self.assertEqual((wait["reason"], wait["wait_wakes"], wait["wait_stable"]),
                         ("wait_budget", 4097, 0))

    def test_model_opening_stationary_and_delayed_detach(self):
        # Stationary inside the Prematch dropship must not count toward 32.
        prematch = [wake("Prematch", player=pilot(time=float(i)), parent=dropship())
                    for i in range(20)]
        delayed = [wake("Playing", player=pilot(time=20.0 + i), parent=dropship())
                   for i in range(20)]
        detached = [wake("Playing", player=pilot(time=40.0 + i), parent=None)
                    for i in range(32)]
        line = run_model(prematch + delayed + detached, formal_wakes(201))
        summary = v3.parse_summary(line, ROUND)
        self.assertTrue(summary["complete"])
        self.assertEqual((summary["wait_wakes"], summary["wait_stable"],
                          summary["saw_prematch"], summary["saw_dropship"],
                          summary["saw_playing"], summary["saw_detached"]),
                         (72, 32, 1, 1, 1, 1))
        self.assertEqual((summary["formal_reads"], summary["intervals"],
                          summary["positive_intervals"], summary["zero_intervals"]),
                         (201, 200, 200, 0))

    def test_pre_game_states_do_not_detach_or_accumulate(self):
        for state in ("WaitingForPlayers", "PickLoadout"):
            model = ProbeModel()
            self.assertFalse(model.wait_ready([wake(state, player=pilot())] * 40))
            self.assertFalse(model.saw_detached)
            self.assertEqual(model.wait_stable, 0)
            intro = [wake(player=pilot(), parent=dropship())]
            self.assertTrue(model.wait_ready(intro + formal_wakes(32)))

    def test_boarding_cannot_transfer_between_players(self):
        intro = [wake(player=pilot(), parent=dropship())]
        for state in ("Prematch", "Playing"):
            for player in (pilot(2), None, pilot(valid=False)):
                events = intro + [wake(state, player=player)] + formal_wakes(32, entity=2)
                result = v3.parse_summary(run_model(events, formal_wakes(201, entity=2)), ROUND)
                self.assertEqual(result["reason"], "opening_identity_changed")
                self.assertFalse(result["complete"])

    def test_minimum_opening_wake_count(self):
        with self.assertRaises(ValueError):
            v3.parse_summary(make_line(wait_wakes=32, wait_resets=0), ROUND)
        self.assertTrue(v3.parse_summary(make_line(wait_wakes=33, wait_resets=0), ROUND)["complete"])

    def test_model_only_playing_and_missing_predecessor(self):
        parked = [wake("Playing", player=pilot(time=float(i)), parent=None)
                  for i in range(40)]
        summary = v3.parse_summary(run_model(parked), ROUND)
        self.assertEqual(summary["reason"], "prematch_missing")
        self.assertFalse(summary["complete"])
        self.assertEqual((summary["saw_prematch"], summary["saw_playing"],
                          summary["formal_reads"], summary["wait_stable"]), (0, 0, 0, 0))
        # Prematch without dropship parent cannot jump straight to Playing.
        no_ship = [wake("Prematch", player=pilot(time=float(i)), parent=None)
                   for i in range(5)]
        summary = v3.parse_summary(run_model(no_ship + parked), ROUND)
        self.assertEqual(summary["reason"], "dropship_not_seen")
        self.assertEqual((summary["saw_prematch"], summary["saw_dropship"],
                          summary["saw_playing"], summary["formal_reads"]), (1, 0, 0, 0))

    def test_model_opening_stationary_budget_and_state_regression(self):
        stationary = [wake("Prematch", player=pilot(time=float(i)), parent=dropship())
                      for i in range(4097)]
        summary = v3.parse_summary(run_model(stationary), ROUND)
        self.assertEqual(summary["reason"], "wait_budget")
        self.assertEqual((summary["wait_wakes"], summary["wait_stable"],
                          summary["formal_reads"], summary["saw_playing"]),
                         (4097, 0, 0, 0))
        # Prematch -> Playing detached -> Prematch again must stop immediately.
        opening = [wake("Prematch", player=pilot(time=float(i)), parent=dropship())
                   for i in range(3)]
        playing = [wake("Playing", player=pilot(time=3.0 + i), parent=None)
                   for i in range(5)]
        back = [wake("Prematch", player=pilot(time=8.0), parent=dropship())]
        summary = v3.parse_summary(run_model(opening + playing + back), ROUND)
        self.assertEqual(summary["reason"], "reentered_prematch")
        self.assertEqual((summary["saw_prematch"], summary["saw_playing"],
                          summary["saw_detached"], summary["formal_reads"]),
                         (1, 1, 1, 0))
        # Prematch -> WaitingForPlayers is a state regression.
        regression = [wake("Prematch", player=pilot(time=0.0), parent=dropship()),
                      wake("WaitingForPlayers", player=pilot(time=1.0), parent=None)]
        summary = v3.parse_summary(run_model(regression), ROUND)
        self.assertEqual(summary["reason"], "state_regressed")
        unknown = [wake("Postmatch", player=pilot(time=0.0), parent=None)]
        self.assertEqual(v3.parse_summary(run_model(unknown), ROUND)["reason"], "unknown_state")

    def test_model_role_gate_before_parent_evidence(self):
        # A non-pilot/titan entity inside a valid dropship parent must not set
        # the normal-pilot dropship evidence flag.
        opening = [wake("Prematch", player=pilot(titan=True), parent=dropship())
                   for _ in range(5)]
        playing = [wake("Playing", player=pilot(time=float(i)), parent=None)
                   for i in range(5)]
        summary = v3.parse_summary(run_model(opening + playing), ROUND)
        self.assertEqual((summary["reason"], summary["saw_prematch"],
                          summary["saw_dropship"], summary["saw_playing"],
                          summary["wait_stable"], summary["formal_reads"]),
                         ("dropship_not_seen", 1, 0, 0, 0, 0))

    def test_model_formal_leave_reboard_parent_and_stall(self):
        prep = ([wake("Prematch", player=pilot(), parent=dropship())]
                + [wake("Playing", player=pilot(time=float(i)), parent=None)
                   for i in range(32)])
        leave = formal_wakes(5) + [wake("Prematch", player=pilot(time=2.0), parent=None)]
        summary = v3.parse_summary(run_model(prep, leave), ROUND)
        self.assertEqual((summary["reason"], summary["formal_wakes"],
                          summary["formal_reads"], summary["intervals"]),
                         ("reentered_prematch", 6, 5, 4))
        left = formal_wakes(5) + [wake("WaitingForPlayers", player=pilot(time=2.0), parent=None)]
        summary = v3.parse_summary(run_model(prep, left), ROUND)
        self.assertEqual((summary["reason"], summary["formal_wakes"], summary["formal_reads"]),
                         ("left_playing", 6, 5))
        reboard = formal_wakes(5) + [wake("Playing", player=pilot(time=2.0),
                                          parent=dropship())]
        summary = v3.parse_summary(run_model(prep, reboard), ROUND)
        self.assertEqual((summary["reason"], summary["formal_wakes"], summary["formal_reads"],
                          summary["saw_detached"]), ("reboarded", 6, 5, 1))
        bad_parent = [wake("Prematch", player=pilot(), parent=dropship(valid=False))]
        summary = v3.parse_summary(run_model(bad_parent), ROUND)
        self.assertEqual((summary["reason"], summary["saw_prematch"],
                          summary["saw_dropship"], summary["formal_reads"]),
                         ("parent_invalid", 1, 0, 0))
        stalled_events = [wake("Playing", player=pilot(time=1.0), parent=None)
                          for _ in range(10)]
        summary = v3.parse_summary(run_model(prep, stalled_events), ROUND)
        self.assertEqual((summary["reason"], summary["formal_reads"],
                          summary["intervals"], summary["zero_intervals"],
                          summary["zero_run_max"]), ("clock_stalled", 9, 8, 8, 8))

    def test_v3_cli_and_mutations(self):
        meta, text = self.load()
        out = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(make_line().encode("ascii")))), \
                contextlib.redirect_stdout(out):
            v3.main(["--check", ROUND])
        data = json.loads(out.getvalue())
        self.assertTrue(data["complete"])
        self.assertEqual(data["formal_reads"], 201)
        err = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(
                make_line(round_id="b" * 32).encode("ascii")))), \
                contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as status:
                v3.main(["--check", ROUND])
        self.assertEqual(status.exception.code, 2)
        self.assertNotIn("PP_CLIENT_PROBE_V3", err.getvalue())
        self.assertNotIn("b" * 32, err.getvalue())

        for bad_meta in (
            dict(meta, Version="0.1.1"),
            dict(meta, ConCommands=[]),
            dict(meta, Scripts=[dict(meta["Scripts"][0], RunOn="SERVER && MP")]),
            dict(meta, Scripts=[dict(meta["Scripts"][0], ClientCallback={"After": "PP_ClientProbe_Init"})]),
        ):
            with self.subTest(meta=bad_meta), self.assertRaises(AssertionError):
                validate_manifest(bad_meta)
        variants = [
            text.replace("PP_CLIENT_PROBE_V3 __ROUND__", "PP_CLIENT_PROBE_V2 __ROUND__"),
            text.replace("PP_CP_STABLE_READS = 32", "PP_CP_STABLE_READS = 1"),
            text.replace("PP_CP_WAIT_WAKES_MAX = 4096", "PP_CP_WAIT_WAKES_MAX = 999999"),
            text.replace("if ( file.waitWakes > PP_CP_WAIT_WAKES_MAX )", "if ( false )"),
            text.replace("if ( file.formalWakes > PP_CP_FORMAL_WAKES_MAX )", "if ( false )"),
            text.replace('if ( !file.sawPrematch )\n                {\n                    PP_ClientProbe_Stop( "prematch_missing" )',
                         'if ( false )\n                {\n                    PP_ClientProbe_Stop( "prematch_missing" )'),
            text.replace('if ( !file.sawDropship )\n                {\n                    PP_ClientProbe_Stop( "dropship_not_seen" )',
                         'if ( false )\n                {\n                    PP_ClientProbe_Stop( "dropship_not_seen" )'),
            text.replace('if ( !IsValid( prematchParent ) )', 'if ( false )', 1),
            text.replace('if ( IsDropship( prematchParent ) )', 'if ( false )', 1),
            text.replace('PP_ClientProbe_Stop( "reboarded" )', 'PP_ClientProbe_Stop( "complete" )', 1),
            text.replace("if ( state != eGameState.Playing )", "if ( false )"),
            text.replace("if ( !file.sawDetached )\n            file.sawDetached = true",
                         "file.sawDetached = true", 1),
            text.replace("if ( file.formalReads > 0 && now < file.timeLast )", "if ( false )"),
            text.replace("if ( file.zeroRun >= PP_CP_STALL_ZERO_LIMIT )", "if ( false )"),
            text.replace("WaitFrame()", "WaitEndFrame()", 1),
            text.replace("int state = GetGameState()", "int state = GetMapName()", 1),
            text.replace("source=client reason=%s", "source=client source_update=1 reason=%s"),
        ]
        for variant in variants:
            self.assertNotEqual(variant, text)
            with self.assertRaises((AssertionError, ValueError)):
                validate_script(variant)
        self.assertEqual(self.load()[1], text)


if __name__ == "__main__":
    unittest.main()
