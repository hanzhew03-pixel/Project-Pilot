import contextlib
import io
import json
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import client_probe_summary as cps

ROOT = Path(__file__).resolve().parents[1]
OLD_DIR = ROOT / "northstar" / "drafts" / "client_probe_0.1.0"
DRAFT_DIR = ROOT / "northstar" / "drafts" / "client_probe_0.1.1"
MODS = ROOT / "northstar" / "mods"
MANIFEST = DRAFT_DIR / "mod.json.txt"
SCRIPT = DRAFT_DIR / "pp_client_probe.gnut.txt"
ROUND = "0123456789abcdef0123456789abcdef"

ORDER = (
    "source", "reason", "wait_wakes", "wait_resets", "wait_stable",
    "formal_wakes", "formal_reads", "intervals", "positive_intervals",
    "zero_intervals", "pos_reads", "vel_reads", "grounded_reads",
    "time_reads", "grounded_true", "zero_run_max", "time_first",
    "time_last", "dt_min", "dt_max",
)
FLOAT_KEYS = {"time_first", "time_last", "dt_min", "dt_max"}
ALLOWED_METHODS = {
    "IsPlayer", "IsTitan", "GetPlayerClass", "GetOrigin", "GetVelocity",
    "IsOnGround",
}
ALLOWED_DIRECT = ALLOWED_METHODS | {
    "if", "while", "IsValid", "IsAlive", "GetLocalClientPlayer",
    "GetLocalViewPlayer", "GetMapName", "Length", "WaitFrame", "Time",
    "printt", "format", "PP_ClientProbe_Init", "PP_ClientProbe_Destroy",
    "PP_ClientProbe_Run", "PP_ClientProbe_Stop", "PP_ClientProbe_Emit",
    "PP_ClientProbe_WaitReady", "PP_ClientProbe_Formal",
}
FORBIDDEN = re.compile(
    r"ConCommand|ClientCommand|SendInput|GetInput|SetOrigin|SetVelocity|"
    r"NSSave|NSLoad|NSDelete|Remote_|GetPlayerArray|GetPlayerNet|"
    r"FrameCount|PlatformTime|IntervalPerTick|WaitEndFrame|SourceUpdate|"
    r"source_update|server_update|server_snapshot|SetPlayer|\.Set[A-Z]|"
    r"Signal\(|EndSignal\("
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
    assert meta.get("Version") == "0.1.1"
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
    assert isinstance(callback, dict)
    assert set(callback) == {"After", "Destroy"}
    assert callback["After"] == "PP_ClientProbe_Init"
    assert callback["Destroy"] == "PP_ClientProbe_Destroy"


def validate_script(text):
    assert text.count("{") == text.count("}")
    assert text.count("__ROUND__") == 1
    for forbidden in FORBIDDEN.finditer(text):
        raise AssertionError(forbidden.group(0))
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
        'const string PP_CP_PREFIX = "PP_CLIENT_PROBE_V2 __ROUND__ "',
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
    assert text.count("thread ") == 1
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
    reasons = set(re.findall(r'PP_ClientProbe_Stop\( "([a-z_]+)" \)', text))
    assert reasons == cps.REASONS, reasons ^ cps.REASONS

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
    assert flat.count("if ( !PP_ClientProbe_WaitReady() ) return") == 1
    assert "if ( !file.active || file.emitted ) return PP_ClientProbe_Formal() }" in flat

    wait = flat.split("bool function PP_ClientProbe_WaitReady()", 1)[1].split("void function PP_ClientProbe_Formal()", 1)[0]
    formal = flat.split("void function PP_ClientProbe_Formal()", 1)[1].split("void function PP_ClientProbe_Run()", 1)[0]
    assert "while ( file.active && !file.emitted )" in wait
    assert index(wait, "WaitFrame()") < index(wait, "file.waitWakes += 1")
    assert index(wait, "file.waitWakes += 1") < index(wait, "if ( file.waitWakes > PP_CP_WAIT_WAKES_MAX )")
    assert 'PP_ClientProbe_Stop( "wait_budget" )' in wait
    assert 'if ( GetMapName() != "mp_angel_city" ) { PP_ClientProbe_Stop( "map_mismatch" ) return false }' in wait
    assert 'entity player = GetLocalClientPlayer()' in wait
    assert 'player.GetPlayerClass() != "pilot"' in wait
    assert "GetLocalViewPlayer()" in wait
    assert "file.anchorPlayer != player" in wait
    assert "!grounded || Length( vel ) >= PP_CP_MOVE_SPEED || Length( pos - file.anchorPos ) > PP_CP_MOVE_DIST" in wait
    assert "file.waitStable += 1" in wait
    assert "if ( file.waitStable >= PP_CP_STABLE_READS ) return true" in wait
    assert wait.count("waitStable = 0") == 3
    assert wait.count("waitResets += 1") == 3

    assert "while ( file.active && !file.emitted )" in formal
    assert index(formal, "WaitFrame()") < index(formal, "file.formalWakes += 1")
    assert index(formal, "file.formalWakes += 1") < index(formal, "if ( file.formalWakes > PP_CP_FORMAL_WAKES_MAX )")
    assert 'PP_ClientProbe_Stop( "formal_budget" )' in formal
    assert 'if ( GetMapName() != "mp_angel_city" ) { PP_ClientProbe_Stop( "map_changed" ) return }' in formal
    assert "if ( !IsValid( player ) ) { PP_ClientProbe_Stop( \"entity_invalid\" ) return }" in formal
    assert 'if ( player != file.anchorPlayer ) { PP_ClientProbe_Stop( "identity_changed" ) return }' in formal
    assert "player != GetLocalViewPlayer()" in formal
    assert "!grounded || Length( vel ) >= PP_CP_MOVE_SPEED || Length( pos - file.anchorPos ) > PP_CP_MOVE_DIST" in formal
    assert "float now = Time()" in formal
    assert "if ( file.formalReads > 0 && now < file.timeLast ) { PP_ClientProbe_Stop( \"clock_rollback\" ) return }" in formal
    assert index(formal, "PP_ClientProbe_Stop( \"clock_rollback\" )") < index(formal, "file.formalReads += 1")
    assert index(formal, "file.formalReads += 1") < index(formal, "file.posReads += 1")
    assert index(formal, "file.groundedTrue += 1") < index(formal, "if ( file.formalReads == 1 )")
    assert "file.intervals += 1" in formal
    assert "file.zeroIntervals += 1" in formal and "file.positiveIntervals += 1" in formal
    assert "if ( file.zeroRun > file.zeroRunMax ) file.zeroRunMax = file.zeroRun" in formal
    assert 'if ( file.zeroRun >= PP_CP_STALL_ZERO_LIMIT ) { PP_ClientProbe_Stop( "clock_stalled" ) return }' in formal
    assert index(formal, "PP_ClientProbe_Stop( \"clock_stalled\" )") < index(formal, "if ( file.formalReads >= PP_CP_TARGET_READS )")
    assert 'if ( file.formalReads >= PP_CP_TARGET_READS ) { PP_ClientProbe_Stop( "complete" ) return }' in formal
    assert "wait 0" not in text


def valid_fields(**overrides):
    values = dict(
        source="client", reason="complete", wait_wakes=40, wait_resets=2,
        wait_stable=32, formal_wakes=201, formal_reads=201, intervals=200,
        positive_intervals=198, zero_intervals=2, pos_reads=201,
        vel_reads=201, grounded_reads=201, time_reads=201,
        grounded_true=201, zero_run_max=1, time_first=1.0,
        time_last=20.8, dt_min=0.0, dt_max=0.1,
    )
    values.update(overrides)
    return values


def make_line(round_id=ROUND, **overrides):
    values = valid_fields(**overrides)
    tokens = ["PP_CLIENT_PROBE_V2", round_id]
    for key in ORDER:
        value = values[key]
        if key in FLOAT_KEYS:
            tokens.append(f"{key}={value:.6f}")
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
        source="client", reason=reason, wait_wakes=40, wait_resets=2,
        wait_stable=32, formal_wakes=reads if wakes is None else wakes,
        formal_reads=reads, intervals=intervals,
        positive_intervals=positive, zero_intervals=zero,
        pos_reads=reads, vel_reads=reads, grounded_reads=reads,
        time_reads=reads, grounded_true=reads, zero_run_max=zero_max,
        time_first=tf, time_last=tl, dt_min=dt_min, dt_max=dt_max,
    )
    fields.update(extra)
    return make_line(**fields)


class ClientProbeRevisionTests(unittest.TestCase):
    def load(self):
        return json.loads(MANIFEST.read_text(encoding="utf-8")), SCRIPT.read_text(encoding="utf-8")

    def test_old_draft_preserved_and_revision_is_text_only(self):
        self.assertEqual(sorted(p.name for p in OLD_DIR.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        old_meta = json.loads((OLD_DIR / "mod.json.txt").read_text(encoding="utf-8"))
        old_script = (OLD_DIR / "pp_client_probe.gnut.txt").read_text(encoding="utf-8")
        self.assertEqual(old_meta["Version"], "0.1.0")
        self.assertIn("PP_CLIENT_PROBE_V1", old_script)
        self.assertNotIn("__ROUND__", old_script)
        self.assertTrue(DRAFT_DIR.is_dir())
        self.assertFalse(DRAFT_DIR.resolve().is_relative_to(MODS.resolve()))
        self.assertEqual(sorted(p.name for p in DRAFT_DIR.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        self.assertFalse((DRAFT_DIR / "mod.json").exists())
        self.assertFalse((DRAFT_DIR / "mod").exists())
        meta, _ = self.load()
        self.assertEqual(meta["Version"], "0.1.1")
        validate_manifest(meta)

    def test_static_script_has_phased_gates_and_independent_bounds(self):
        _, text = self.load()
        validate_script(text)
        self.assertEqual(cps.TARGET_READS, 201)
        self.assertEqual(cps.STABLE_READS, 32)
        self.assertEqual(cps.WAIT_WAKES_MAX, 4096)
        self.assertEqual(cps.FORMAL_WAKES_MAX, 512)
        self.assertEqual(cps.STALL_ZERO_LIMIT, 8)

    def test_template_format_matches_parser_and_has_unique_round(self):
        _, text = self.load()
        self.assertEqual(text.count("__ROUND__"), 1)
        with self.assertRaises(ValueError):
            cps.parse_summary(make_line(round_id="__ROUND__"), "__ROUND__")
        fmt_match = re.search(r'PP_CP_PREFIX \+ "((?:\\.|[^"\\])*)"', text)
        self.assertIsNotNone(fmt_match)
        fmt = fmt_match.group(1)
        values = valid_fields()
        args = tuple(values[key] for key in ORDER if key != "source")
        rendered = fmt % args
        line = "PP_CLIENT_PROBE_V2 " + ROUND + " " + rendered + "\n"
        result = cps.parse_summary(line, ROUND)
        self.assertEqual(result["reason"], "complete")
        self.assertTrue(result["complete"])
        self.assertEqual(result["formal_reads"], 201)
        self.assertEqual(result["intervals"], 200)
        self.assertEqual((result["positive_intervals"], result["zero_intervals"]), (198, 2))
        self.assertEqual(result["zero_run_max"], 1)
        self.assertEqual(result["time_first_raw"], 1.0)
        self.assertEqual(result["dt_max_raw"], 0.1)
        for key in result:
            self.assertNotIn("rate", key)
            self.assertNotIn("hz", key)
            self.assertNotIn("source_update", key)
        crlf = line.replace("\n", "\r\n").encode("ascii")
        self.assertEqual(cps.parse_summary(crlf, ROUND), result)

    def test_parser_rejects_old_round_truncation_duplicates_and_malformed(self):
        good = make_line()
        for raw in (
            good[:-1], good.replace(ROUND, "b" * 32), good.encode("ascii") + b"\r",
            good + good, good + make_line(reason="complete"),
            partial("movement", 5) + good,
            good.replace("source=client", "source=server"),
            good.replace(" reason=complete", " reason=unknown"),
            good.replace("pos_reads=201", "pos_reads=200 pos_reads=201"),
            good.replace("pos_reads=201 ", ""),
            good.replace("dt_max=0.100000", "dt_max=0.100000 extra=1"),
            good.replace("dt_max=0.100000", "dt_max=nan"),
            good.replace("dt_max=0.100000", "dt_max=-0.100000"),
            good.replace("dt_max=0.100000", "dt_max=0.1000000"),
            good.replace("reason=complete", "reason=complete  source=client"),
            good + "\n",
            b"\xff\xfe\n",
        ):
            with self.subTest(raw=raw if isinstance(raw, str) else repr(raw)), self.assertRaises(ValueError):
                cps.parse_summary(raw, ROUND)
        with self.assertRaises(ValueError):
            cps.parse_summary(good, "bad")
        with self.assertRaises(ValueError):
            cps.parse_summary(good, "b" * 32)

    def test_parser_rejects_count_conflicts_and_fake_success(self):
        bad_lines = [
            make_line(formal_reads=200, formal_wakes=200, intervals=199,
                      positive_intervals=198, zero_intervals=1, zero_run_max=1,
                      pos_reads=200, vel_reads=200, grounded_reads=200,
                      time_reads=200, grounded_true=200),
            make_line(intervals=199),
            make_line(positive_intervals=199, zero_intervals=2),
            make_line(pos_reads=200),
            make_line(vel_reads=200),
            make_line(grounded_reads=200),
            make_line(time_reads=200),
            make_line(grounded_true=200),
            make_line(zero_run_max=0),
            make_line(zero_intervals=0, positive_intervals=200, zero_run_max=1,
                      dt_min=0.1),
            make_line(zero_intervals=8, positive_intervals=192, zero_run_max=8),
            make_line(wait_stable=31),
            make_line(formal_wakes=200),
            make_line(wait_wakes=4097),
            make_line(formal_wakes=513),
            partial("movement", 201, wakes=201),
            partial("clock_stalled", 9, zero=7, zero_max=7, wakes=9),
            partial("clock_stalled", 8, zero=7, zero_max=7, wakes=8),
            partial("clock_rollback", 0, wakes=1, wait_wakes=1, wait_stable=0),
            partial("movement", 4, wakes=5, wait_stable=31),
            partial("wait_budget", 0, wakes=0, wait_wakes=4096),
            partial("formal_budget", 200, wakes=512, wait_stable=32),
            make_line(reason="map_mismatch", formal_wakes=1, formal_reads=1,
                      intervals=0, positive_intervals=0, zero_intervals=0,
                      pos_reads=1, vel_reads=1, grounded_reads=1, time_reads=1,
                      grounded_true=1, zero_run_max=0, time_first=1.0,
                      time_last=1.0, dt_min=0.0, dt_max=0.0),
        ]
        for line in bad_lines:
            with self.subTest(line=line[:100]), self.assertRaises(ValueError):
                cps.parse_summary(line, ROUND)

    def test_rejects_unattainable_spans_and_extrema(self):
        for line in (
            make_line(time_last=21.0),  # 198 positive intervals of at most 0.1
            make_line(time_last=1.0),
            make_line(dt_max=0.0),
            make_line(dt_max=21.0),
            make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                      dt_min=0.1, dt_max=0.11, time_last=21.0),  # max must occur
            make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                      dt_min=0.09, dt_max=0.1, time_last=21.0),  # min must occur
            partial("destroyed", 2, dt_min=0.09, dt_max=0.1),
            partial("clock_stalled", 9, zero=8, zero_max=8, time_last=1.1),
            partial("clock_stalled", 9, zero=8, zero_max=8, dt_max=0.1),
        ):
            with self.subTest(line=line), self.assertRaises(ValueError):
                cps.parse_summary(line, ROUND)

    def test_rounding_of_raw_time_and_boundary_runs(self):
        # At 1/60 raw unit per interval the six-place printout cannot sum exactly.
        rounded = make_line(positive_intervals=200, zero_intervals=0, zero_run_max=0,
                            dt_min=1/60, dt_max=1/60, time_last=1+200/60)
        self.assertTrue(cps.parse_summary(rounded, ROUND)["complete"])
        # 25 positive intervals allow 26 zero runs of at most seven.
        bounded = make_line(positive_intervals=25, zero_intervals=175, zero_run_max=7,
                            time_last=3.5)
        self.assertTrue(cps.parse_summary(bounded, ROUND)["complete"])
        stalled = partial("clock_stalled", 17, zero=15, zero_max=8)
        self.assertFalse(cps.parse_summary(stalled, ROUND)["complete"])

    def test_rejects_impossible_zero_streaks_and_wake_counts(self):
        for line in (
            make_line(positive_intervals=24, zero_intervals=176, zero_run_max=7,
                      time_last=3.4),
            partial("clock_stalled", 18, zero=16, zero_max=8),
            make_line(wait_wakes=32, wait_resets=1),
            partial("wait_budget", 0, wait_wakes=4097, wait_stable=32),
            partial("map_mismatch", 0, wait_wakes=0, wait_resets=0, wait_stable=0),
            partial("movement", 0, wakes=0),
            partial("clock_rollback", 4, wakes=4),
            partial("destroyed", 5, wakes=7),
            partial("clock_stalled", 9, wakes=10, zero=8, zero_max=8),
        ):
            with self.subTest(line=line), self.assertRaises(ValueError):
                cps.parse_summary(line, ROUND)

    def test_parser_accepts_valid_failures_and_separates_zero_intervals(self):
        cases = [
            partial("map_mismatch", 0, wakes=0, wait_wakes=1, wait_resets=0, wait_stable=0),
            partial("wait_budget", 0, wakes=0, wait_wakes=4097, wait_resets=50, wait_stable=31),
            partial("entity_invalid", 4, wakes=5),
            partial("identity_changed", 4, wakes=5),
            partial("context_changed", 4, wakes=5),
            partial("map_changed", 4, wakes=5),
            partial("movement", 4, wakes=5),
            partial("clock_rollback", 1, wakes=2),
            partial("clock_stalled", 9, wakes=9, zero=8, zero_max=8),
            partial("formal_budget", 200, wakes=513),
            partial("destroyed", 0, wakes=0, wait_wakes=5, wait_resets=1, wait_stable=2),
            partial("destroyed", 9, wakes=9, zero=1, zero_max=1),
        ]
        for line in cases:
            with self.subTest(line=line[:90]):
                result = cps.parse_summary(line, ROUND)
                self.assertFalse(result["complete"])
                self.assertNotEqual(result["reason"], "complete")
                self.assertEqual(result["intervals"], max(result["formal_reads"] - 1, 0))
                self.assertEqual(result["positive_intervals"] + result["zero_intervals"],
                                 result["intervals"])
                self.assertEqual(result["pos_reads"], result["formal_reads"])
                for key in result:
                    self.assertNotIn("rate", key)
                    self.assertNotIn("hz", key)
                    self.assertNotIn("source_update", key)
        stalled = cps.parse_summary(partial("clock_stalled", 9, wakes=9, zero=8, zero_max=8), ROUND)
        self.assertEqual((stalled["formal_reads"], stalled["intervals"],
                          stalled["zero_intervals"], stalled["positive_intervals"],
                          stalled["zero_run_max"]), (9, 8, 8, 0, 8))
        complete_zero = cps.parse_summary(
            make_line(zero_intervals=1, positive_intervals=199, zero_run_max=1), ROUND)
        self.assertEqual((complete_zero["formal_reads"], complete_zero["intervals"],
                          complete_zero["zero_intervals"]), (201, 200, 1))

    def test_synthetic_sequences_map_to_parser_accounting(self):
        def from_times(times, reason="complete", **extra):
            reads = len(times)
            intervals = max(reads - 1, 0)
            zero = 0
            run = zero_max = 0
            positive_dts = []
            for a, b in zip(times, times[1:]):
                dt = b - a
                if dt == 0.0:
                    zero += 1
                    run += 1
                    zero_max = max(zero_max, run)
                else:
                    run = 0
                    positive_dts.append(dt)
            fields = dict(
                reason=reason, formal_wakes=reads, formal_reads=reads,
                intervals=intervals, positive_intervals=intervals - zero,
                zero_intervals=zero, pos_reads=reads, vel_reads=reads,
                grounded_reads=reads, time_reads=reads, grounded_true=reads,
                zero_run_max=zero_max,
                time_first=times[0] if reads else 0.0,
                time_last=times[-1] if reads else 0.0,
                dt_min=min(positive_dts) if positive_dts else
                       (0.0 if zero else 0.0),
                dt_max=max(positive_dts) if positive_dts else
                       (0.0 if zero else 0.0),
            )
            if zero:
                fields["dt_min"] = 0.0
            if intervals == 0:
                fields["dt_min"] = fields["dt_max"] = 0.0
            fields.update(extra)
            return make_line(**fields)

        even = [i * 0.05 for i in range(201)]
        result = cps.parse_summary(from_times(even), ROUND)
        self.assertEqual((result["formal_reads"], result["intervals"],
                          result["zero_intervals"], result["positive_intervals"]),
                         (201, 200, 0, 200))
        mixed = [0.0, 0.1, 0.1, 0.2, 0.2] + [0.2 + i * 0.1 for i in range(1, 197)]
        result = cps.parse_summary(from_times(mixed), ROUND)
        self.assertEqual((result["formal_reads"], result["intervals"],
                          result["zero_intervals"], result["positive_intervals"],
                          result["zero_run_max"]), (201, 200, 2, 198, 1))
        stalled = cps.parse_summary(
            from_times([1.0] * 9, reason="clock_stalled"), ROUND)
        self.assertEqual((stalled["formal_reads"], stalled["intervals"],
                          stalled["zero_intervals"], stalled["zero_run_max"]),
                         (9, 8, 8, 8))
        with self.assertRaises(ValueError):
            cps.parse_summary(from_times([1.0] * 201), ROUND)

    def test_cli_accepts_one_line_and_rejects_wrong_round(self):
        stdout = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(make_line().encode("ascii")))), \
                contextlib.redirect_stdout(stdout):
            cps.main(["--check", ROUND])
        data = json.loads(stdout.getvalue())
        self.assertTrue(data["complete"])
        self.assertEqual(data["formal_reads"], 201)
        stderr = io.StringIO()
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(
                make_line(round_id="b" * 32).encode("ascii")))), \
                contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as status:
                cps.main(["--check", ROUND])
        self.assertEqual(status.exception.code, 2)
        self.assertNotIn("PP_CLIENT_PROBE_V2", stderr.getvalue())
        self.assertNotIn("b" * 32, stderr.getvalue())

    def test_manifest_and_script_mutations_rejected(self):
        meta, text = self.load()
        for bad_meta in (
            dict(meta, Version="0.1.0"),
            dict(meta, ConCommands=[]),
            dict(meta, Scripts=[dict(meta["Scripts"][0], RunOn="SERVER && MP")]),
            dict(meta, Scripts=[dict(meta["Scripts"][0], UICallback={"After": "X"})]),
            dict(meta, Scripts=[dict(meta["Scripts"][0],
                                     ClientCallback={"After": "PP_ClientProbe_Init"})]),
        ):
            with self.subTest(meta=bad_meta), self.assertRaises(AssertionError):
                validate_manifest(bad_meta)
        variants = [
            text.replace("PP_CP_STABLE_READS = 32", "PP_CP_STABLE_READS = 1"),
            text.replace("PP_CP_WAIT_WAKES_MAX = 4096", "PP_CP_WAIT_WAKES_MAX = 999999"),
            text.replace('if ( GetMapName() != "mp_angel_city" )\n        {\n            PP_ClientProbe_Stop( "map_mismatch" )',
                         'if ( false )\n        {\n            PP_ClientProbe_Stop( "map_mismatch" )'),
            text.replace("if ( file.waitWakes > PP_CP_WAIT_WAKES_MAX )", "if ( false )"),
            text.replace("if ( file.formalWakes > PP_CP_FORMAL_WAKES_MAX )", "if ( false )"),
            text.replace("if ( player != file.anchorPlayer )", "if ( false )", 1),
            text.replace("if ( file.formalReads > 0 && now < file.timeLast )", "if ( false )"),
            text.replace("if ( file.zeroRun >= PP_CP_STALL_ZERO_LIMIT )", "if ( false )"),
            text.replace("if ( file.formalReads >= PP_CP_TARGET_READS )", "if ( false )"),
            text.replace("file.formalReads += 1", "file.formalReads = 0\n        file.formalReads += 1", 1),
            text.replace('PP_ClientProbe_Stop( "complete" )', 'PP_ClientProbe_Emit( "complete" )'),
            text.replace("vector pos = player.GetOrigin()", "player.SetOrigin( <0,0,0> )\n        vector pos = player.GetOrigin()", 1),
            text.replace("WaitFrame()", "WaitEndFrame()", 1),
            text.replace("source=client reason=%s", "source=client source_update=1 reason=%s"),
            text.replace("dt_max=%.6f", "dt_max=%.6f hz=1"),
            text.replace("if ( file.emitted )\n        return", "if ( false )\n        return"),
        ]
        for variant in variants:
            self.assertNotEqual(variant, text)
            with self.assertRaises(AssertionError):
                validate_script(variant)
        self.assertEqual(self.load()[1], text)


if __name__ == "__main__":
    unittest.main()
