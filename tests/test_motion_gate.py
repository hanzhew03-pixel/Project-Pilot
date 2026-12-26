"""Synthetic contract checks. These fixtures never qualify as real evidence."""
import copy
import json
import subprocess
import sys
import unittest

from tools.motion_gate import (evaluate, trial_score, REQUIRED, REQUIRED_EVENT,
                               VERSION, TRIALS)


def fixture(n=TRIALS):
    manifest = dict(protocol=VERSION, revision="example", frozen=True, reviewed=True,
                    sessions=[f"s{i}" for i in range(TRIALS)], excluded=["training"])
    rows = []
    for i in range(n):
        pairs = {}
        for skill, fields in REQUIRED.items():
            real = dict.fromkeys(fields, 100)
            real["events"] = [REQUIRED_EVENT[skill]]
            pairs[skill] = dict(real=real, sim=copy.deepcopy(real))
        rows.append(dict(session=f"s{i}", source_id=f"src{i}", origin="heldout_real",
                         independent=True, revision="example", pairs=pairs))
    return manifest, rows


class MotionGateTests(unittest.TestCase):
    def test_exact_inclusive_mean(self):
        m, rows = fixture()
        for row in rows:
            jump = row["pairs"]["jump"]
            jump["real"]["apex"] = .3
            jump["sim"]["apex"] = .33
        result = evaluate(m, rows)
        self.assertEqual(result["status"], "eligible_for_review")
        self.assertEqual(result["mean_similarity"]["jump"], .9)
        rows[0]["pairs"]["jump"]["sim"]["apex"] = .33000000000000007
        result = evaluate(m, rows)
        self.assertEqual(result["joint_passes"], 45)
        self.assertEqual(result["below_mean_minimum"], ["jump"])
        self.assertEqual(result["status"], "blocked")

    def test_cli_decimal_precision(self):
        m, rows = fixture()
        for r in rows:
            r["pairs"]["brake"]["sim"]["stop_distance"] = 90.0
        raw = json.dumps(dict(manifest=m, rows=rows))
        for value, code in [("90.0", 0), ("89.999999999999999999", 1),
                            ("1e-99999", 2), ("1e999999999999999999999999", 2)]:
            result = subprocess.run([sys.executable,"-B","-S","-m","tools.motion_gate"],
                                    input=raw.replace("90.0", value).encode(),
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode, code, value)

    def test_empty(self):
        result = evaluate(*fixture(0))
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["joint_lower95"], 0)
        self.assertIsNone(result["mean_similarity"]["sprint"])

    def test_incomplete(self):
        self.assertEqual(evaluate(*fixture(TRIALS-1))["status"], "blocked")

    def test_known_exact_bound(self):
        m, rows = fixture()
        rows[0]["pairs"]["wall_kick"]["sim"]["range"] = 70
        r = evaluate(m, rows)
        self.assertAlmostEqual(r["joint_lower95"], .90097568318)
        self.assertEqual(r["status"], "eligible_for_review")
        rows[1]["pairs"]["slide"]["sim"]["distance"] = 75
        # Each discipline individually has at most one miss, but the joint
        # success count has two failures in different sessions.
        self.assertEqual(evaluate(m, rows)["status"], "blocked")

    def test_no_compensation(self):
        m, rows = fixture()
        for row in rows:
            row["pairs"]["jump"]["sim"]["apex"] = 90
        self.assertEqual(evaluate(m, rows)["joint_passes"], TRIALS)
        rows[0]["pairs"]["jump"]["sim"]["apex"] = 89
        self.assertEqual(evaluate(m, rows)["status"], "blocked")

    def test_missing_contact_blocks_even_one(self):
        m, rows = fixture()
        rows[0]["pairs"]["collision"]["sim"]["events"] = ["ground"]
        self.assertEqual(evaluate(m, rows)["status"], "blocked")

    def test_same_values_but_wrong_order(self):
        m, rows = fixture(1)
        p = rows[0]["pairs"]["wall_run"]
        p["real"]["events"] = ["wall", "ground"]
        p["sim"]["events"] = ["ground", "wall"]
        self.assertEqual(evaluate(m, rows)["event_mismatches"], 1)

    def test_bad_provenance(self):
        for key, value in (("independent", 1), ("origin", "synthetic"),
                           ("revision", "retry"), ("source_id", "training"),
                           ("session", "s1"), ("source_id", "src1")):
            m, rows = fixture(2)
            rows[0][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                evaluate(m, rows)

    def test_manifest(self):
        for key, bad in (("frozen", False), ("sessions", ["s0"]*TRIALS),
                         ("reviewed", 1), ("excluded", ["s1"]), ("protocol", "old")):
            m, rows = fixture(1)
            m[key] = bad
            with self.assertRaises(ValueError):
                evaluate(m, rows)

    def test_missing_mechanic(self):
        m, rows = fixture(1)
        del rows[0]["pairs"]["air_turn"]
        with self.assertRaises(ValueError):
            evaluate(m, rows)

    def test_reject_bad_measurements(self):
        for value in (True, float("nan"), float("inf"), 0, -1, 10**400, "100"):
            m, rows = fixture(1)
            rows[0]["pairs"]["sprint"]["real"]["speed"] = value
            with self.assertRaises(ValueError):
                evaluate(m, rows)

    def test_zero_rule(self):
        real = dict(contact_time=1, travel=1, tangential_speed=0, events=["impact"])
        self.assertEqual(trial_score("collision", real, real), (1, True))
        self.assertEqual(trial_score("collision", real, dict(real, tangential_speed=.01)), (0, True))

    def test_cli_fails_closed(self):
        for data in (b'', b'{"rows":[],"rows":[],"manifest":{}}', b'not-for-output'):
            r = subprocess.run([sys.executable, "-B", "-S", "-m", "tools.motion_gate"],
                               input=data, capture_output=True, timeout=10)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(json.loads(r.stdout)["status"], "blocked")
            self.assertNotIn(b'not-for-output', r.stdout+r.stderr)
