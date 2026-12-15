import inspect
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import test_firewall_v2_contract as v2_contract
from tools import firewall_result_review as review

ATTEMPT = v2_contract.ATTEMPT
LEGACY_CONTEXT = "legacy-v1"
V2_CONTEXT = "v2-simulated"
KNOWN_VERSIONS = frozenset({LEGACY_CONTEXT, V2_CONTEXT})
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PHASE_HINTS = frozenset({
    "success", "aborted_before_create", "effective_unconfirmed",
    "aborted_after_create_cleaned", "cleanup_or_unknown",
    "legacy_aborted_cleaned", "unknown",
})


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


def compute_exit_from_state(state):
    """无害子端逻辑：仅从合成字段状态计算 v2 退出码，不接收预期退出码。"""
    if (type(state) is not dict or set(state) != set(review.RESULT_FIELDS)
            or any(type(value) is not str for value in state.values())):
        return 22
    fields_text = render(state)
    # Bind to the simulated launch, never to the submitted result itself.
    attempt_id = ATTEMPT
    if review.review_result_text(fields_text, attempt_id, 20)[
        "classification"
    ] == "success":
        return 20
    base21 = review.review_result_text(fields_text, attempt_id, 21)
    if base21["classification"] == "aborted_before_create":
        return 121
    if base21["classification"] == "effective_unconfirmed":
        return 122
    if base21["classification"] == "aborted_after_create_cleaned":
        return 123
    return 22


def decode_parent_phase_hint(launch_version, launch_result, exit_code):
    """父端纯函数：只读版本、启动/等待结果和退出码，返回阶段提示字符串。"""
    if type(launch_version) is not str or launch_version not in KNOWN_VERSIONS:
        return "unknown"
    if type(launch_result) is not str or launch_result != "completed":
        return "unknown"
    if type(exit_code) is not int:
        return "unknown"
    if exit_code == 20:
        return "success"
    if exit_code == 22:
        return "cleanup_or_unknown"
    if exit_code == 21:
        return "legacy_aborted_cleaned"
    if launch_version == V2_CONTEXT:
        if exit_code == 121:
            return "aborted_before_create"
        if exit_code == 122:
            return "effective_unconfirmed"
        if exit_code == 123:
            return "aborted_after_create_cleaned"
    return "unknown"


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
CONTRADICTION_ZERO = fields(
    CREATE_STARTED="False", PLAN_RESULT="ok", PLAN_REASON="none",
    CLEANUP_STATUS="ok", RESIDUE="false",
)
FIXTURES = {
    "success": SUCCESS,
    "precreate": PRECREATE,
    "effective": EFFECTIVE,
    "post_other": POST_OTHER,
    "cleanup_anomaly": CLEANUP_ANOMALY,
    "residue": RESIDUE,
    "contradiction": CONTRADICTION,
    "contradiction_zero": CONTRADICTION_ZERO,
}


def run_state_child(state):
    payload = json.dumps(state, sort_keys=True)
    self_path = str(Path(__file__).resolve())
    return subprocess.run(
        [sys.executable, self_path, "--compute-v2-exit", payload],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
        creationflags=CREATE_NO_WINDOW,
    )


class FirewallV2EndToEndTests(unittest.TestCase):
    def test_child_computes_exit_code_from_state_and_parent_only_hints(self):
        expected = {
            "success": (20, "success"),
            "precreate": (121, "aborted_before_create"),
            "effective": (122, "effective_unconfirmed"),
            "post_other": (123, "aborted_after_create_cleaned"),
            "cleanup_anomaly": (22, "cleanup_or_unknown"),
            "residue": (22, "cleanup_or_unknown"),
            "contradiction": (22, "cleanup_or_unknown"),
            "contradiction_zero": (22, "cleanup_or_unknown"),
        }
        actual_codes = set()
        for name, state in FIXTURES.items():
            with self.subTest(name=name):
                self.assertFalse(
                    any(key.lower() in {"expected", "expected_code",
                                        "exit_code"}
                        for key in state)
                )
                child = run_state_child(state)
                self.assertEqual(child.returncode, compute_exit_from_state(state))
                expected_code, expected_hint = expected[name]
                self.assertEqual(child.returncode, expected_code)
                self.assertEqual(child.stdout, "")
                self.assertEqual(child.stderr, "")
                actual_codes.add(child.returncode)

                hint = decode_parent_phase_hint(
                    V2_CONTEXT, "completed", child.returncode
                )
                self.assertIn(hint, PHASE_HINTS)
                self.assertEqual(hint, expected_hint)
                json.dumps(hint)
                # Decoder returns only a stage hint string, never field data.
                self.assertIsInstance(hint, str)

                text = render(state)
                if name == "success":
                    base = review.review_result_text(text, ATTEMPT, 20)
                    self.assertEqual(base["classification"], "success")
                elif name in ("precreate", "effective", "post_other"):
                    base = review.review_result_text(text, ATTEMPT, 21)
                    self.assertEqual(base["classification"], expected_hint)
                else:
                    base = review.review_result_text(text, ATTEMPT, 22)
                    self.assertIn(
                        base["classification"], {"cleanup_anomaly", "unknown"}
                    )
                    self.assertNotIn(hint, {
                        "success", "aborted_before_create",
                        "effective_unconfirmed",
                        "aborted_after_create_cleaned",
                    })
        self.assertEqual(actual_codes, {20, 22, 121, 122, 123})

    def test_missing_fields_behavior_preserved(self):
        for exit_code in (20, 21, 22, 121, 122, 123):
            result = v2_contract.review_v2_simulated(
                None, ATTEMPT, exit_code, V2_CONTEXT
            )
            self.assertEqual(result["classification"], "unknown")
            self.assertIsNone(result["fields"])

    def test_old_21_and_unknown_version_and_launch_failures_are_unknown(self):
        # Old 21 is never subdivided in either recognized context.
        for version in (V2_CONTEXT, LEGACY_CONTEXT):
            with self.subTest(version=version, code=21):
                self.assertEqual(
                    decode_parent_phase_hint(version, "completed", 21),
                    "legacy_aborted_cleaned",
                )
        # New codes only in explicit known v2 context.
        for code, hint in (
            (121, "aborted_before_create"),
            (122, "effective_unconfirmed"),
            (123, "aborted_after_create_cleaned"),
        ):
            with self.subTest(code=code, version="v2"):
                self.assertEqual(
                    decode_parent_phase_hint(V2_CONTEXT, "completed", code),
                    hint,
                )
            with self.subTest(code=code, version="legacy"):
                self.assertEqual(
                    decode_parent_phase_hint(LEGACY_CONTEXT, "completed", code),
                    "unknown",
                )
        # 20/22 retain old handling only under known versions.
        for version in (V2_CONTEXT, LEGACY_CONTEXT):
            self.assertEqual(
                decode_parent_phase_hint(version, "completed", 20), "success"
            )
            self.assertEqual(
                decode_parent_phase_hint(version, "completed", 22),
                "cleanup_or_unknown",
            )
        # Unknown versions: every exit code unknown.
        for version in (None, "", "v1", "v2", "V2-SIMULATED", "unknown-v9",
                        object()):
            for code in (20, 21, 22, 121, 122, 123):
                with self.subTest(version=type(version).__name__, code=code):
                    self.assertEqual(
                        decode_parent_phase_hint(version, "completed", code),
                        "unknown",
                    )
        # Launch/wait failures and missing/unknown result: unknown.
        for result in ("launch_failed", "timeout", "missing", "wait_failed",
                       "cancelled", "", None, "unknown"):
            for version in (V2_CONTEXT, LEGACY_CONTEXT):
                for code in (20, 21, 22, 121, 122, 123, None):
                    with self.subTest(result=result, version=version,
                                      code=code):
                        self.assertEqual(
                            decode_parent_phase_hint(version, result, code),
                            "unknown",
                        )
        # Unexpected exit codes/types: unknown.
        class BadObject:
            def __str__(self):
                raise AssertionError("must not stringify")

            def __repr__(self):
                raise AssertionError("must not repr")

        for code in (0, 1, 7, 90, 91, 120, 124, 255, -1, 999,
                     True, False, None, 121.0, "121", object(), BadObject()):
            with self.subTest(code=type(code).__name__):
                hint = decode_parent_phase_hint(
                    V2_CONTEXT, "completed", code
                )
                self.assertEqual(hint, "unknown")
                json.dumps(hint)

    def test_stale_or_malformed_state_cannot_report_success(self):
        stale = "a" * 32
        cases = [
            dict(SUCCESS, ATTEMPT_ID=stale, RULE_NAME=review.RULE_PREFIX + stale),
            dict(SUCCESS, EXTRA="unexpected"),
            {k: v for k, v in SUCCESS.items() if k != "RESIDUE"},
            dict(SUCCESS, CREATE_STARTED=True),
            None,
        ]
        for state in cases:
            child = run_state_child(state)
            self.assertEqual(child.returncode, 22)
            self.assertEqual((child.stdout, child.stderr), ("", ""))
            self.assertEqual(
                decode_parent_phase_hint(V2_CONTEXT, "completed", child.returncode),
                "cleanup_or_unknown",
            )

    def test_unhashable_launch_metadata_is_unknown(self):
        for value in ([], {}):
            self.assertEqual(decode_parent_phase_hint(value, "completed", 20), "unknown")
            self.assertEqual(decode_parent_phase_hint(V2_CONTEXT, value, 20), "unknown")

    def test_decoder_signature_and_no_side_channel(self):
        signature = inspect.signature(decode_parent_phase_hint)
        self.assertEqual(
            list(signature.parameters),
            ["launch_version", "launch_result", "exit_code"],
        )
        source = inspect.getsource(decode_parent_phase_hint)
        for forbidden in (
            "open(", "stdout", "stderr", "read_text", "subprocess",
            "print(", "input(", "environ", "sys.argv",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--compute-v2-exit":
        state = json.loads(sys.argv[2])
        raise SystemExit(compute_exit_from_state(state))
    unittest.main()
