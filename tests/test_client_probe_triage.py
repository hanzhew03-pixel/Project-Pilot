import unittest
from pathlib import Path
from .test_client_probe_log_extract import ROUND, OTHER, render_failure, render
from tools.client_probe_triage import triage, CLIENT, BOOT, INTRO

T = "[2026-01-01] [23:59:59] "
V = CLIENT + render_failure(reason="unknown_state") + "\n"
S = T + CLIENT + "PP_GATE_NUM_V1 " + ROUND + " -3\n"


class TriageTests(unittest.TestCase):
    def test_legacy(self):
        line = T + BOOT + "\n" + T + V
        server = "[2026-01-02] [00:00:00] " + sorted(INTRO)[0] + "\n"
        self.assertEqual(triage(line.encode(), server.encode(), ROUND), dict(
            kind="early_unknown", reads=0, state_code=None, boot_delta_s=0,
            intro_delta_s=1, intro_bucket="positive"))

    def test_optional(self):
        row = triage(S + T + V, None, ROUND)
        self.assertEqual(row["state_code"], -3)
        self.assertEqual(row["intro_bucket"], "missing")
        self.assertNotIn(ROUND, str(row))
        self.assertIsNone(row["boot_delta_s"])

    def test_out_of_context(self):
        for line in (S + S + T + V, S.replace(ROUND, OTHER) + T + V, T + V + S,
                     S.replace("-3", "2147483648") + T + V, T + V + T + V,
                     S + T + CLIENT + render() + "\n", S.replace("CL]", "SV]") + T + V,
                     S.replace("NUM_", "NU\nM_") + T + V, T + V.rstrip(),
                     T.replace("23:", "25:") + V, T + V + T + BOOT + "\n"):
            with self.subTest(index=len(line)), self.assertRaises(ValueError):
                triage(line, None, ROUND)

    def test_normal_and_unrelated(self):
        raw = T + CLIENT + render() + "\n"
        self.assertEqual(triage(raw, None, ROUND)["reads"], 201)
        with self.assertRaises(ValueError):
            triage(T + V, S, ROUND)

    def test_candidate_change_is_narrow(self):
        drafts = Path(__file__).resolve().parents[1] / "northstar" / "drafts"
        def script(version):
            return (drafts / ("client_probe_" + version) / "pp_client_probe.gnut.txt").read_text(encoding="utf-8")
        before, after = script("0.1.2"), script("0.1.3")
        self.assertEqual(after.count("__ROUND__"), 1)
        self.assertEqual(after.count("PP_GATE_NUM_V1"), 1)
        self.assertIn('PP_GATE_NUM_V1 %s %d", PP_CP_ROUND, state', after)
        restored = after.replace('const string PP_CP_ROUND = "__ROUND__"', 'const string PP_CP_PREFIX = "PP_CLIENT_PROBE_V3 __ROUND__ "')
        restored = restored.replace('"PP_CLIENT_PROBE_V3 " + PP_CP_ROUND + " " +', 'PP_CP_PREFIX +')
        self.assertEqual([line for line in restored.splitlines() if "PP_GATE_NUM_V1" not in line], before.splitlines())
