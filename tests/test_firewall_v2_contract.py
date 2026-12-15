import json
import shutil
import subprocess
import unittest

from tools import firewall_result_review as review

ROOT = None
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ATTEMPT = "0123456789abcdef0123456789abcdef"
V2_CONTEXT = "v2-simulated"
LEGACY_CONTEXT = "legacy-v1"
V2_EXIT_STAGE = {
    121: "aborted_before_create",
    122: "effective_unconfirmed",
    123: "aborted_after_create_cleaned",
}
V2_REASON_CODES = {
    121: "v2_exit121_aborted_before_create",
    122: "v2_exit122_effective_unconfirmed",
    123: "v2_exit123_aborted_after_create_cleaned",
}
LEGACY_21_STAGES = frozenset(V2_EXIT_STAGE.values())
V2_CLASSIFICATIONS = frozenset({
    "success", "aborted_before_create", "effective_unconfirmed",
    "aborted_after_create_cleaned", "cleanup_anomaly",
    "legacy_aborted_cleaned", "unknown",
})
V2_RESULT_REASONS = frozenset({
    *V2_REASON_CODES.values(), "legacy_exit21_original_meaning",
    "v2_exit_fields_conflict", "unknown_launch_context",
    "invalid_expected_exit", "exit_code_unexpected", "missing_output",
    "invalid_encoding", "invalid_format", "duplicate_field",
    "missing_field", "unexpected_field", "invalid_enum",
    "invalid_combination", "stale_attempt", "stale_rule_name",
    "exit_code_mismatch", "invalid_expected_attempt", "path_unsafe",
    "read_error",
})


def safe_exit_code(exit_code):
    return exit_code if type(exit_code) is int else None


def unknown(reason_code, exit_code):
    return {
        "classification": "unknown",
        "reason_code": reason_code,
        "exit_code": safe_exit_code(exit_code),
        "fields": None,
    }


def review_v2_simulated(fields_text, expected_attempt_id, exit_code,
                        launch_context):
    """纯函数：仅在已知 v2 模拟上下文解释 121/122/123；不改原解析器。"""
    if launch_context not in (LEGACY_CONTEXT, V2_CONTEXT):
        return unknown("unknown_launch_context", exit_code)
    if type(exit_code) is not int:
        return unknown("invalid_expected_exit", exit_code)
    if launch_context == LEGACY_CONTEXT:
        if exit_code in V2_EXIT_STAGE:
            return unknown("exit_code_unexpected", exit_code)
        result = review.review_result_text(
            fields_text, expected_attempt_id, exit_code
        )
        if exit_code == 21 and result["classification"] in LEGACY_21_STAGES:
            return {
                "classification": "legacy_aborted_cleaned",
                "reason_code": "legacy_exit21_original_meaning",
                "exit_code": 21,
                "fields": result["fields"],
            }
        return result
    if exit_code in (20, 22):
        return review.review_result_text(
            fields_text, expected_attempt_id, exit_code
        )
    if exit_code in V2_EXIT_STAGE:
        base = review.review_result_text(fields_text, expected_attempt_id, 21)
        expected_stage = V2_EXIT_STAGE[exit_code]
        if base["classification"] == "unknown":
            return unknown(base["reason_code"], exit_code)
        if base["classification"] != expected_stage:
            return unknown("v2_exit_fields_conflict", exit_code)
        return {
            "classification": expected_stage,
            "reason_code": V2_REASON_CODES[exit_code],
            "exit_code": exit_code,
            "fields": base["fields"],
        }
    if exit_code == 21:
        base = review.review_result_text(fields_text, expected_attempt_id, 21)
        if base["classification"] in LEGACY_21_STAGES:
            return {
                "classification": "legacy_aborted_cleaned",
                "reason_code": "legacy_exit21_original_meaning",
                "exit_code": 21,
                "fields": base["fields"],
            }
        return base
    return unknown("exit_code_unexpected", exit_code)


def fields(**changes):
    data = {
        "ATTEMPT_ID": ATTEMPT,
        "RULE_NAME": review.RULE_PREFIX + ATTEMPT,
        "CREATE_STARTED": "False",
        "PLAN_RESULT": "aborted",
        "PLAN_REASON": "port_in_use",
        "CLEANUP_STATUS": "nothing_to_remove",
        "RESIDUE": "false",
    }
    data.update(changes)
    return data


def render(values):
    return "".join(f"{key}={values[key]}\n" for key in review.RESULT_FIELDS)


SUCCESS = fields(
    CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
    CLEANUP_STATUS="ok", RESIDUE="false",
)
PRECREATE = fields()
EFFECTIVE = fields(
    CREATE_STARTED="True", PLAN_RESULT="aborted",
    PLAN_REASON="effective_not_confirmed",
    CLEANUP_STATUS="ok", RESIDUE="false",
)
POST_OTHER = fields(
    CREATE_STARTED="True", PLAN_RESULT="aborted",
    PLAN_REASON="effective_rule_mismatch",
    CLEANUP_STATUS="ok", RESIDUE="false",
)
CLEANUP_ANOMALY = fields(
    CREATE_STARTED="True", PLAN_RESULT="aborted",
    PLAN_REASON="rule_query_failed",
    CLEANUP_STATUS="cleanup_query_failed", RESIDUE="unknown",
)
RESIDUE = fields(
    CREATE_STARTED="True", PLAN_RESULT="aborted",
    PLAN_REASON="rule_query_failed", CLEANUP_STATUS="residue",
    RESIDUE="true",
)
CONTRADICTION = fields(
    CREATE_STARTED="True", PLAN_RESULT="aborted", PLAN_REASON="port_in_use",
    CLEANUP_STATUS="persistent_missing", RESIDUE="unknown",
)
FIXTURES = {
    "success": render(SUCCESS),
    "precreate": render(PRECREATE),
    "effective": render(EFFECTIVE),
    "post_other": render(POST_OTHER),
    "cleanup_anomaly": render(CLEANUP_ANOMALY),
    "residue": render(RESIDUE),
    "contradiction": render(CONTRADICTION),
}


class FirewallV2ContractTests(unittest.TestCase):
    def assert_result_shape(self, result):
        self.assertEqual(
            set(result),
            {"classification", "reason_code", "exit_code", "fields"},
        )
        self.assertIn(result["classification"], V2_CLASSIFICATIONS)
        self.assertIn(result["reason_code"], V2_RESULT_REASONS)
        self.assertIsInstance(result["reason_code"], str)
        self.assertTrue(
            result["exit_code"] is None or type(result["exit_code"]) is int
        )
        json.dumps(result)
        if result["classification"] == "unknown":
            self.assertIsNone(result["fields"])

    def test_existing_seven_field_verifier_baseline(self):
        expected = (
            ("success", 20, "success", "exit20_fields_match"),
            ("precreate", 21, "aborted_before_create",
             "exit21_aborted_before_create"),
            ("effective", 21, "effective_unconfirmed",
             "exit21_effective_not_confirmed"),
            ("post_other", 21, "aborted_after_create_cleaned",
             "exit21_aborted_after_create_cleaned"),
            ("cleanup_anomaly", 22, "cleanup_anomaly",
             "exit22_cleanup_anomaly"),
            ("residue", 22, "cleanup_anomaly", "exit22_cleanup_anomaly"),
            ("contradiction", 21, "unknown", "invalid_combination"),
            ("contradiction", 22, "unknown", "invalid_combination"),
        )
        for name, exit_code, classification, reason_code in expected:
            with self.subTest(name=name, exit_code=exit_code):
                result = review.review_result_text(
                    FIXTURES[name], ATTEMPT, exit_code
                )
                self.assertEqual(result["classification"], classification)
                self.assertEqual(result["reason_code"], reason_code)

    def test_v2_codes_only_map_matching_21_compatible_fields(self):
        cases = (
            (121, "precreate", "aborted_before_create",
             "v2_exit121_aborted_before_create"),
            (122, "effective", "effective_unconfirmed",
             "v2_exit122_effective_unconfirmed"),
            (123, "post_other", "aborted_after_create_cleaned",
             "v2_exit123_aborted_after_create_cleaned"),
        )
        for exit_code, name, stage, reason_code in cases:
            with self.subTest(exit_code=exit_code):
                result = review_v2_simulated(
                    FIXTURES[name], ATTEMPT, exit_code, V2_CONTEXT
                )
                self.assert_result_shape(result)
                self.assertEqual(result["classification"], stage)
                self.assertEqual(result["reason_code"], reason_code)
                self.assertEqual(result["exit_code"], exit_code)
                self.assertNotEqual(result["classification"], "success")
                base = review.review_result_text(
                    FIXTURES[name], ATTEMPT, 21
                )
                self.assertEqual(base["classification"], stage)

        conflict_cases = (
            (121, "effective"), (121, "post_other"), (121, "success"),
            (121, "cleanup_anomaly"), (121, "residue"),
            (122, "precreate"), (122, "post_other"), (122, "success"),
            (122, "cleanup_anomaly"), (122, "residue"),
            (123, "precreate"), (123, "effective"), (123, "success"),
            (123, "cleanup_anomaly"), (123, "residue"),
            (121, "contradiction"), (122, "contradiction"),
            (123, "contradiction"),
        )
        for exit_code, name in conflict_cases:
            with self.subTest(exit_code=exit_code, name=name):
                result = review_v2_simulated(
                    FIXTURES[name], ATTEMPT, exit_code, V2_CONTEXT
                )
                self.assert_result_shape(result)
                self.assertEqual(result["classification"], "unknown")
                self.assertIsNone(result["fields"])

    def test_exit_20_22_handling_preserved_and_not_downgraded(self):
        for context in (V2_CONTEXT, LEGACY_CONTEXT):
            with self.subTest(context=context, case="success"):
                result = review_v2_simulated(
                    FIXTURES["success"], ATTEMPT, 20, context
                )
                self.assertEqual(result["classification"], "success")
                self.assertEqual(result["reason_code"], "exit20_fields_match")
            with self.subTest(context=context, case="anomaly"):
                result = review_v2_simulated(
                    FIXTURES["cleanup_anomaly"], ATTEMPT, 22, context
                )
                self.assertEqual(result["classification"], "cleanup_anomaly")
                self.assertEqual(result["reason_code"], "exit22_cleanup_anomaly")
            with self.subTest(context=context, case="residue"):
                result = review_v2_simulated(
                    FIXTURES["residue"], ATTEMPT, 22, context
                )
                self.assertEqual(result["classification"], "cleanup_anomaly")
            with self.subTest(context=context, case="anomaly_as_20"):
                result = review_v2_simulated(
                    FIXTURES["cleanup_anomaly"], ATTEMPT, 20, context
                )
                self.assertEqual(result["classification"], "unknown")
            with self.subTest(context=context, case="success_as_22"):
                result = review_v2_simulated(
                    FIXTURES["success"], ATTEMPT, 22, context
                )
                self.assertEqual(result["classification"], "unknown")
            for exit_code in (121, 122, 123):
                with self.subTest(context=context, code=exit_code):
                    if context == LEGACY_CONTEXT:
                        result = review_v2_simulated(
                            FIXTURES["cleanup_anomaly"], ATTEMPT,
                            exit_code, context
                        )
                        self.assertEqual(result["classification"], "unknown")
                        self.assertEqual(
                            result["reason_code"], "exit_code_unexpected"
                        )

    def test_old_exit21_never_infers_stage(self):
        for context in (V2_CONTEXT, LEGACY_CONTEXT):
            for name in ("precreate", "effective", "post_other"):
                with self.subTest(context=context, name=name):
                    result = review_v2_simulated(
                        FIXTURES[name], ATTEMPT, 21, context
                    )
                    self.assert_result_shape(result)
                    self.assertEqual(
                        result["classification"], "legacy_aborted_cleaned"
                    )
                    self.assertEqual(
                        result["reason_code"], "legacy_exit21_original_meaning"
                    )
                    self.assertNotIn(result["classification"], LEGACY_21_STAGES)
            for name in ("contradiction", "cleanup_anomaly"):
                with self.subTest(context=context, bad=name):
                    result = review_v2_simulated(
                        FIXTURES[name], ATTEMPT, 21, context
                    )
                    self.assertEqual(result["classification"], "unknown")
                    self.assertIsNone(result["fields"])

    def test_unknown_version_unexpected_exit_and_no_result(self):
        good_fields = FIXTURES["effective"]
        for context in (None, "", "v1", "v2", "V2-SIMULATED", "unknown-v9",
                        object()):
            for exit_code in (20, 21, 22, 121, 122, 123):
                with self.subTest(context=type(context).__name__,
                                  exit_code=exit_code):
                    result = review_v2_simulated(
                        good_fields, ATTEMPT, exit_code, context
                    )
                    self.assert_result_shape(result)
                    self.assertEqual(result["classification"], "unknown")
                    self.assertEqual(
                        result["reason_code"], "unknown_launch_context"
                    )
                    self.assertIsNone(result["fields"])

        for name in ("success", "precreate", "effective", "post_other",
                     "cleanup_anomaly", "residue", "contradiction"):
            for exit_code in (20, 21, 22, 121, 122, 123):
                for context in (V2_CONTEXT, LEGACY_CONTEXT):
                    with self.subTest(name=name, exit_code=exit_code,
                                      context=context):
                        for empty in (None, "", " ", "\n"):
                            result = review_v2_simulated(
                                empty, ATTEMPT, exit_code, context
                            )
                            self.assert_result_shape(result)
                            self.assertEqual(result["classification"], "unknown")
                            self.assertIsNone(result["fields"])

        class BadObject:
            def __str__(self):
                raise AssertionError("must not stringify")

            def __repr__(self):
                raise AssertionError("must not repr")

        for exit_code in (0, 7, 90, 91, 120, 124, 255, -1, 999,
                          True, False, None, 121.0, "121", object(),
                          BadObject()):
            with self.subTest(exit_code=type(exit_code).__name__):
                result = review_v2_simulated(
                    good_fields, ATTEMPT, exit_code, V2_CONTEXT
                )
                self.assert_result_shape(result)
                self.assertEqual(result["classification"], "unknown")
                self.assertIsNone(result["fields"])
                if type(exit_code) is not int:
                    self.assertIsNone(result["exit_code"])

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_direct_parent_reads_child_exit_code_with_harmless_powershell_stub(self):
        codes = (0, 7, 20, 21, 22, 121, 122, 123)
        for code in codes:
            with self.subTest(mode="python_parent", code=code):
                direct = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     f"exit {code}"],
                    capture_output=True, text=True, timeout=30,
                    creationflags=CREATE_NO_WINDOW,
                )
                self.assertEqual(direct.returncode, code)
            with self.subTest(mode="powershell_parent", code=code):
                parent_script = (
                    "$exe = Join-Path $env:SystemRoot "
                    "'System32\\WindowsPowerShell\\v1.0\\powershell.exe'; "
                    "$p = Start-Process -FilePath $exe -ArgumentList "
                    "@('-NoProfile','-NonInteractive','-Command','exit " +
                    str(code) + "') -WindowStyle Hidden -Wait -PassThru; "
                    "Write-Output ('CHILD_EXIT=' + $p.ExitCode)"
                )
                parent = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     parent_script],
                    capture_output=True, text=True, timeout=30,
                    creationflags=CREATE_NO_WINDOW,
                )
                self.assertEqual(parent.returncode, 0, parent.stderr)
                self.assertEqual(parent.stdout.strip(), f"CHILD_EXIT={code}")


if __name__ == "__main__":
    unittest.main()
