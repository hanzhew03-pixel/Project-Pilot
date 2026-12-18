import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRAFT_DIR = ROOT / "northstar" / "drafts" / "client_probe_0.1.0"
MODS = ROOT / "northstar" / "mods"
MANIFEST = DRAFT_DIR / "mod.json.txt"
SCRIPT = DRAFT_DIR / "pp_client_probe.gnut.txt"

ALLOWED_METHODS = {
    "IsPlayer", "IsTitan", "GetPlayerClass", "GetOrigin", "GetVelocity",
    "IsOnGround",
}
REQUIRED_CALLS = (
    "GetLocalClientPlayer()", "IsValid(", "IsAlive(", "player.IsPlayer()",
    "player.IsTitan()", "player.GetPlayerClass()", "player.GetOrigin()",
    "player.GetVelocity()", "player.IsOnGround()", "Time()", "WaitFrame()",
    "printt(", "format(",
)
FORBIDDEN = re.compile(
    r"ConCommand|ClientCommand|SendInput|GetInput|SetOrigin|SetVelocity|"
    r"NSSave|NSLoad|NSDelete|Remote_|GetPlayerArray|GetPlayerNet|"
    r"FrameCount|PlatformTime|IntervalPerTick|WaitEndFrame|SourceUpdate|"
    r"source_update|server_update|server_snapshot|SetPlayer|\.Set[A-Z]"
)


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def validate_manifest(meta):
    assert isinstance(meta, dict)
    assert set(meta) == {"Name", "Description", "Version", "LoadPriority", "Scripts"}
    assert meta.get("Name") == "ProjectPilot.ClientObservation.Draft"
    assert meta.get("Version") == "0.1.0"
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
    assert "void function PP_ClientProbe_Init()" in text
    assert "void function PP_ClientProbe_Destroy()" in text
    assert "global function PP_ClientProbe_Init" in text
    assert "global function PP_ClientProbe_Destroy" in text
    assert "const string PP_CP_PREFIX = \"PP_CLIENT_PROBE_V1 \"" in text
    assert "const int PP_CP_TARGET_READS = 201" in text
    assert not FORBIDDEN.search(text), FORBIDDEN.search(text).group(0)
    for call in REQUIRED_CALLS:
        assert call in text, call
    methods = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(", text))
    assert methods <= ALLOWED_METHODS, methods - ALLOWED_METHODS
    # Static regression guard for direct calls only, not a Squirrel parser.
    code = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', " ", text, flags=re.S)
    direct = set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", code))
    allowed = ALLOWED_METHODS | {
        "if", "while", "IsValid", "IsAlive", "WaitFrame", "GetLocalClientPlayer",
        "Time", "printt", "format", "PP_ClientProbe_Init", "PP_ClientProbe_Destroy",
        "PP_ClientProbe_Run", "PP_ClientProbe_Emit",
    }
    assert direct <= allowed, direct - allowed
    assert text.count("printt(") == 1
    assert text.count("format(") == 1
    assert text.count("thread ") == 1
    assert "thread PP_ClientProbe_Run()" in text
    fmt_match = re.search(r'PP_CP_PREFIX \+ "((?:\\.|[^"\\])*)"', text)
    assert fmt_match is not None
    fmt = fmt_match.group(1).lower()
    for forbidden in ("hz", "rate=", "server_update=", "source_update="):
        assert forbidden not in fmt, forbidden
    for forbidden in ("wait ", "while ( true )", "Signal(", "EndSignal("):
        assert forbidden not in text, forbidden

    flat = compact(text)
    assert (
        "void function PP_ClientProbe_Init() { "
        "if ( file.active || file.done ) return "
        "file.active = true thread PP_ClientProbe_Run() }"
    ) in flat
    assert (
        "void function PP_ClientProbe_Destroy() { file.active = false }"
    ) in flat
    run = flat.split("void function PP_ClientProbe_Run()", 1)[1]
    assert run.index("while ( file.active && !file.done )") < run.index("WaitFrame()")
    wait_at = run.index("WaitFrame()")
    check_at = run.index("if ( !file.active ) return")
    player_at = run.index("entity player = GetLocalClientPlayer()")
    guard_at = run.index(
        "if ( !IsValid( player ) || !player.IsPlayer() || player.IsTitan() "
        "|| player.GetPlayerClass() != \"pilot\" || !IsAlive( player ) )"
    )
    origin_at = run.index("vector pos = player.GetOrigin()")
    velocity_at = run.index("vector vel = player.GetVelocity()")
    grounded_at = run.index("bool grounded = player.IsOnGround()")
    time_at = run.index("float now = Time()")
    assert wait_at < check_at < player_at < guard_at < origin_at < velocity_at < grounded_at < time_at
    assert run.count("file.posReads += 1") == 1
    assert run.count("file.velReads += 1") == 1
    assert run.count("file.groundedReads += 1") == 1
    assert run.count("file.timeReads += 1") == 1
    assert "if ( file.calls >= PP_CP_TARGET_READS )" in run
    assert "file.done = true" in run and "file.active = false" in run
    assert 'PP_ClientProbe_Emit( "complete" )' in run
    assert run.rstrip().endswith("} }")
    assert run.count("PP_ClientProbe_Emit(") == 1


class ClientProbeDraftTests(unittest.TestCase):
    def load(self):
        return json.loads(MANIFEST.read_text(encoding="utf-8")), SCRIPT.read_text(encoding="utf-8")

    def test_draft_is_text_only_outside_mods(self):
        self.assertTrue(DRAFT_DIR.is_dir())
        self.assertFalse(DRAFT_DIR.resolve().is_relative_to(MODS.resolve()))
        self.assertEqual(sorted(p.name for p in DRAFT_DIR.iterdir()),
                         ["mod.json.txt", "pp_client_probe.gnut.txt"])
        self.assertFalse((DRAFT_DIR / "mod.json").exists())
        self.assertFalse((DRAFT_DIR / "mod").exists())
        meta, _ = self.load()
        validate_manifest(meta)

    def test_draft_uses_only_verified_read_only_apis(self):
        _, text = self.load()
        validate_script(text)
        for token in ("source=client", "time_first=%.6f", "reason=%s"):
            self.assertIn(token, text)
        for forbidden in ("hz", "20Hz", "rate=", "server_update=", "source_update="):
            self.assertNotIn(forbidden, text.lower())

    def test_mutated_manifest_or_script_rejected(self):
        meta, text = self.load()
        bad_meta = json.loads(json.dumps(meta))
        bad_meta["Scripts"][0]["RunOn"] = "SERVER && MP"
        with self.assertRaises(AssertionError):
            validate_manifest(bad_meta)
        bad_meta = json.loads(json.dumps(meta))
        bad_meta["ConCommands"] = []
        with self.assertRaises(AssertionError):
            validate_manifest(bad_meta)
        bad_meta = json.loads(json.dumps(meta))
        del bad_meta["Scripts"][0]["ClientCallback"]["Destroy"]
        with self.assertRaises(AssertionError):
            validate_manifest(bad_meta)
        variants = [
            text.replace("vector pos = player.GetOrigin()",
                         "player.SetOrigin( <0,0,0> ) vector pos = player.GetOrigin()"),
            text.replace("float now = Time()",
                         'float now = Time() ClientCommand( "quit" )'),
            text.replace("float now = Time()",
                         "int f = FrameCount() float now = Time()"),
            text.replace("WaitFrame()", "WaitEndFrame()", 1),
            text.replace("source=client calls=%d", "source=client hz=%d calls=%d"),
            text.replace("file.active = true\n    thread PP_ClientProbe_Run()",
                         "file.active = false\n    thread PP_ClientProbe_Run()"),
            text.replace("if ( file.calls >= PP_CP_TARGET_READS )",
                         "if ( true )"),
        ]
        for variant in variants:
            self.assertNotEqual(variant, text)
            with self.assertRaises(AssertionError):
                validate_script(variant)
        self.assertEqual(self.load()[1], text)

    def test_unlisted_callbacks_and_global_calls_are_rejected(self):
        meta, text = self.load()
        callback = {"After": "Unknown"}
        bad_script = dict(meta["Scripts"][0], UICallback=callback)
        for changed in (dict(meta, UICallback=callback), dict(meta, Scripts=[bad_script])):
            with self.assertRaises(AssertionError):
                validate_manifest(changed)
        for extra in ("UnknownFunction()", "UnknownFunction  (  )"):
            with self.assertRaises(AssertionError):
                validate_script(text.replace("WaitFrame()", extra + "\n        WaitFrame()"))

    def test_summary_format_is_raw_and_parseable(self):
        _, text = self.load()
        match = re.search(r'PP_CP_PREFIX \+ "((?:\\.|[^"\\])*)"', text)
        self.assertIsNotNone(match)
        fmt = match.group(1)
        keys = [part.split("=", 1)[0] for part in fmt.split()]
        self.assertEqual(keys, [
            "source", "calls", "skips", "pos_reads", "vel_reads",
            "grounded_reads", "time_reads", "time_first", "time_last",
            "dt_min", "dt_max", "zero_dt", "back_dt", "grounded_true", "reason",
        ])
        self.assertNotIn("%.2f", fmt)
        rendered = fmt % (
            201, 0, 201, 201, 201, 201, 1.25, 11.25, 0.05, 0.08, 0, 0, 201,
            "complete",
        )
        line = "PP_CLIENT_PROBE_V1 " + rendered
        values = dict(part.split("=", 1) for part in line.split()[1:])
        self.assertEqual(values["source"], "client")
        self.assertEqual(values["calls"], "201")
        self.assertEqual(values["reason"], "complete")
        self.assertEqual(float(values["dt_max"]), 0.08)
        for forbidden in ("hz", "rate", "server_update", "source_update"):
            self.assertNotIn(forbidden, line.lower())


if __name__ == "__main__":
    unittest.main()
