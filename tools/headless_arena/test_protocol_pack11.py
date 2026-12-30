"""Unit tests for 10-maneuver motion-90-v1 preflight protocol pack (protocol_pack11.py)."""
from pathlib import Path
import sys
import unittest

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for p in (str(_HERE), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

import protocol_pack11 as pp
from tools import motion_gate


class ProtocolPackTests(unittest.TestCase):
    def test_canonical_10_maneuvers_pass_60hz_and_20hz_with_callbacks(self):
        traces = pp.build_canonical_10_rollouts()
        self.assertEqual(set(traces.keys()), set(motion_gate.REQUIRED.keys()))

        a60 = pp.audit_sampling_cadence(traces, stride=1, preserve_callbacks=True)
        self.assertEqual(a60["passing_maneuvers"], 10)

        a20_cb = pp.audit_sampling_cadence(traces, stride=3, preserve_callbacks=True)
        self.assertEqual(a20_cb["hz"], 20.0)
        self.assertEqual(a20_cb["passing_maneuvers"], 10)

        # Frame-only 10 Hz polling must expose quantization risk (never silently mask it)
        a10_raw = pp.audit_sampling_cadence(traces, stride=6, preserve_callbacks=False)
        self.assertEqual(a10_raw["hz"], 10.0)
        self.assertLess(a10_raw["passing_maneuvers"], 10)

    def test_oblique_collision_separation_matches_report113_values(self):
        col = pp.audit_oblique_collision_separation()
        self.assertAlmostEqual(col["first_contact_tangent_hu_s"], 109.88, delta=0.2)
        self.assertAlmostEqual(col["sustained_push_tangent_hu_s"], 117.13, delta=0.2)
        self.assertGreater(col["relative_gap"], 0.05)

    def test_46_session_template_is_unfrozen_unreviewed_and_balanced(self):
        tpl = pp.generate_46_session_template("rev-candidate")
        m = tpl["manifest"]
        self.assertEqual(m["protocol"], motion_gate.VERSION)
        self.assertEqual(len(m["sessions"]), 46)
        self.assertFalse(m["frozen"])
        self.assertFalse(m["reviewed"])
        self.assertEqual(len(tpl["schedule"]), 46)
        # Verify tools.motion_gate rejects unfrozen template fail-closed
        with self.assertRaises(ValueError):
            motion_gate.evaluate(m, [])
        modes = {item["order_mode"] for item in tpl["schedule"]}
        self.assertEqual(modes, {"forward", "reverse", "shuffled"})

    def test_v2_schema_coverage_passes_9_of_10_and_flags_collision_impact_gap(self):
        cov = pp.audit_v2_schema_coverage()
        self.assertEqual(cov["ready_maneuvers"], 9)
        self.assertEqual(cov["ready_with_surveyed_contact_plane"], 10)
        self.assertEqual(cov["total_maneuvers"], 10)
        # Raw MOTION_V2 without surveyed plane still flags collision fail-closed
        self.assertEqual(cov["schema_gaps"], ["collision"])
        self.assertTrue(cov["maneuvers"]["wall_kick"]["v2_ready"])
        # With surveyed wall plane, collision passes at >99.9% on both 60 Hz and 20 Hz!
        self.assertTrue(cov["collision_with_surveyed_plane"]["60hz"]["passed_90"])
        self.assertTrue(cov["collision_with_surveyed_plane"]["20hz"]["passed_90"])
        self.assertGreater(cov["collision_with_surveyed_plane"]["20hz"]["score"], 0.999)

    def test_synthetic_46_session_rehearsal_matches_44_blocked_45_eligible_and_rejects_dev_cohort(self):
        r44 = pp.run_synthetic_gate_rehearsal("rehearsal_44", passing_sessions=44)
        self.assertEqual(r44["gate_result"]["status"], "blocked")
        self.assertEqual(r44["gate_result"]["joint_passes"], 44)
        self.assertLess(r44["gate_result"]["joint_lower95"], 0.90)

        r45 = pp.run_synthetic_gate_rehearsal("rehearsal_45", passing_sessions=45)
        self.assertEqual(r45["gate_result"]["status"], "eligible_for_review")
        self.assertEqual(r45["gate_result"]["joint_passes"], 45)
        self.assertGreaterEqual(r45["gate_result"]["joint_lower95"], 0.90)

        # Dev cohort contamination (pr2_development_ab) MUST fail closed in motion_gate.evaluate!
        contaminated = [dict(row) for row in r45["rows"]]
        contaminated[0]["source_id"] = "pr2_development_ab"
        with self.assertRaises(ValueError):
            motion_gate.evaluate(r45["manifest"], contaminated)


if __name__ == "__main__":
    unittest.main()
