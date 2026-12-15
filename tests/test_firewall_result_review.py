import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import firewall_result_review as review

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ATTEMPT = "0123456789abcdef0123456789abcdef"
OTHER_ATTEMPT = "fedcba9876543210fedcba9876543210"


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


class FirewallResultReviewTests(unittest.TestCase):
    def assert_classification(self, text, exit_code, classification,
                              reason_code, expected_attempt=ATTEMPT):
        result = review.review_result_text(text, expected_attempt, exit_code)
        self.assertEqual(result["classification"], classification)
        self.assertEqual(result["reason_code"], reason_code)
        self.assertEqual(result["exit_code"], exit_code)
        if classification != "unknown":
            self.assertEqual(result["fields"]["ATTEMPT_ID"], expected_attempt)
        else:
            self.assertIsNone(result["fields"])
        self.assertTrue(result["classification"] in review.CLASSIFICATIONS)
        self.assertTrue(result["reason_code"] in review.REASON_CODES)

    def test_success_exit20(self):
        data = fields(CREATE_STARTED="True", PLAN_RESULT="ok",
                      PLAN_REASON="none", CLEANUP_STATUS="ok",
                      RESIDUE="false")
        self.assert_classification(render(data), 20, "success",
                                   "exit20_fields_match")

    def test_aborted_before_create_exit21(self):
        self.assert_classification(
            render(fields()), 21, "aborted_before_create",
            "exit21_aborted_before_create",
        )
        data = fields(PLAN_REASON="policy_unavailable")
        self.assert_classification(
            render(data), 21, "aborted_before_create",
            "exit21_aborted_before_create",
        )

    def test_effective_unconfirmed_exit21(self):
        data = fields(
            CREATE_STARTED="True", PLAN_RESULT="aborted",
            PLAN_REASON="effective_not_confirmed",
            CLEANUP_STATUS="ok", RESIDUE="false",
        )
        self.assert_classification(
            render(data), 21, "effective_unconfirmed",
            "exit21_effective_not_confirmed",
        )

    def test_aborted_after_create_cleaned_exit21(self):
        data = fields(
            CREATE_STARTED="True", PLAN_RESULT="aborted",
            PLAN_REASON="effective_rule_mismatch",
            CLEANUP_STATUS="ok", RESIDUE="false",
        )
        self.assert_classification(
            render(data), 21, "aborted_after_create_cleaned",
            "exit21_aborted_after_create_cleaned",
        )

    def test_cleanup_anomaly_exit22(self):
        cases = (
            fields(
                CREATE_STARTED="True", PLAN_RESULT="aborted",
                PLAN_REASON="rule_query_failed",
                CLEANUP_STATUS="cleanup_query_failed", RESIDUE="unknown",
            ),
            fields(
                CREATE_STARTED="True", PLAN_RESULT="cleanup_failed",
                PLAN_REASON="none", CLEANUP_STATUS="residue", RESIDUE="true",
            ),
            fields(
                CREATE_STARTED="False", PLAN_RESULT="aborted",
                PLAN_REASON="port_in_use", CLEANUP_STATUS="not_created",
                RESIDUE="unknown",
            ),
            fields(
                CREATE_STARTED="False", PLAN_RESULT="aborted",
                PLAN_REASON="port_in_use",
                CLEANUP_STATUS="cleanup_query_failed", RESIDUE="unknown",
            ),
        )
        for data in cases:
            with self.subTest(data=data):
                self.assert_classification(
                    render(data), 22, "cleanup_anomaly",
                    "exit22_cleanup_anomaly",
                )

    def test_missing_stale_and_unexpected_exit_are_unknown(self):
        data = fields()
        cases = (
            (None, 21, "missing_output"),
            ("", 21, "missing_output"),
            (render(fields(ATTEMPT_ID=OTHER_ATTEMPT)), 21, "stale_attempt"),
            (render(fields(RULE_NAME=review.RULE_PREFIX + OTHER_ATTEMPT)),
             21, "stale_rule_name"),
            (render(data), 0, "exit_code_unexpected"),
            (render(data), 7, "exit_code_unexpected"),
            (render(data), None, "invalid_expected_exit"),
            (render(data), True, "invalid_expected_exit"),
            (render(data), 21.0, "invalid_expected_exit"),
        )
        for text, exit_code, reason_code in cases:
            with self.subTest(text=text, exit_code=exit_code):
                self.assert_classification(
                    text, exit_code, "unknown", reason_code
                )
        result = review.review_result_text(render(data), "bad", 21)
        self.assertEqual(result["classification"], "unknown")
        self.assertEqual(result["reason_code"], "invalid_expected_attempt")

    def test_invalid_content_never_returns_known_classification(self):
        base = fields()
        raw = render(base)
        cases = (
            (raw + "EXTRA=1\n", "unexpected_field"),
            (raw.replace("RESIDUE=false\n", ""), "missing_field"),
            (raw.replace("RESIDUE=false\n", "RESIDUE=false\nRESIDUE=false\n"),
             "duplicate_field"),
            ("garbage\n" + raw, "invalid_format"),
            (raw.replace("\n", "\r"), "invalid_format"),
            (raw + "\n", "invalid_format"),
            (raw.replace("PLAN_RESULT=aborted", "PLAN_RESULT=weird"),
             "invalid_enum"),
            (raw.replace("PLAN_REASON=port_in_use", "PLAN_REASON=other"),
             "invalid_enum"),
            (raw.replace("CLEANUP_STATUS=nothing_to_remove",
                         "CLEANUP_STATUS=other"), "invalid_enum"),
            (raw.replace("RESIDUE=false", "RESIDUE=False"), "invalid_enum"),
            (raw.replace("CREATE_STARTED=False", "CREATE_STARTED=false"),
             "invalid_enum"),
            (raw.replace("ATTEMPT_ID=", "ATTEMPT_ID= "),
             "stale_attempt"),
            (raw.replace("x", "y", 0) + "\x00", "invalid_encoding"),
            ("中文" + raw, "invalid_encoding"),
        )
        for text, reason_code in cases:
            with self.subTest(reason_code=reason_code, text=text[:40]):
                result = review.review_result_text(text, ATTEMPT, 21)
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], reason_code)
                self.assertIsNone(result["fields"])

    def test_exit_and_field_contradictions_are_unknown(self):
        success = fields(
            CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
            CLEANUP_STATUS="ok", RESIDUE="false",
        )
        effective = fields(
            CREATE_STARTED="True", PLAN_RESULT="aborted",
            PLAN_REASON="effective_not_confirmed",
            CLEANUP_STATUS="ok", RESIDUE="false",
        )
        cases = (
            (render(success), 21),
            (render(success), 22),
            (render(fields()), 20),
            (render(fields()), 22),
            (render(effective), 20),
            (render(effective), 22),
            (render(fields(CLEANUP_STATUS="ok", RESIDUE="true")), 21),
            (render(fields(PLAN_RESULT="failed")), 22),
            (render(fields(CREATE_STARTED="True", PLAN_RESULT="aborted",
                            PLAN_REASON="none", CLEANUP_STATUS="ok",
                            RESIDUE="false")), 22),
        )
        for text, exit_code in cases:
            with self.subTest(exit_code=exit_code, text=text[:40]):
                result = review.review_result_text(text, ATTEMPT, exit_code)
                self.assertEqual(result["classification"], "unknown")
                self.assertIn(result["reason_code"], {
                    "exit_code_mismatch", "invalid_combination",
                })
                self.assertIsNone(result["fields"])

    def test_bytes_and_file_boundaries(self):
        text = render(fields(CREATE_STARTED="True", PLAN_RESULT="ok",
                             PLAN_REASON="none", CLEANUP_STATUS="ok",
                             RESIDUE="false"))
        crlf = text.replace("\n", "\r\n").encode("utf-8")
        bom = b"\xef\xbb\xbf" + crlf
        self.assertEqual(
            review.review_result_bytes(crlf, ATTEMPT, 20)["classification"],
            "success",
        )
        self.assertEqual(
            review.review_result_bytes(bom, ATTEMPT, 20)["classification"],
            "success",
        )
        for data, reason_code in (
            (b"\xff\xfe" + text.encode("utf-16-le"), "invalid_encoding"),
            (b"\xef\xbb\xbf", "missing_output"),
            (b"x" * (review.MAX_RESULT_BYTES + 1), "invalid_format"),
            ("中文".encode("utf-8"), "invalid_encoding"),
        ):
            with self.subTest(reason_code=reason_code):
                result = review.review_result_bytes(data, ATTEMPT, 20)
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], reason_code)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.txt"
            path.write_bytes(bom)
            self.assertEqual(
                review.review_result_file(path, ATTEMPT, 20)["classification"],
                "success",
            )
            missing = Path(folder) / "missing.txt"
            self.assertEqual(
                review.review_result_file(missing, ATTEMPT, 20)["reason_code"],
                "missing_output",
            )
            with patch.object(review, "_is_reparse", return_value=False):
                result = review.review_result_file(Path(folder), ATTEMPT, 20)
                self.assertEqual(result["reason_code"], "path_unsafe")

    def test_fixed_enums_match_locked_script(self):
        text = DOC.read_text(encoding="utf-8")
        blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
        main = blocks[1]
        outputs = re.findall(r'Write-Output\s+"([^"]+)"', main)
        self.assertEqual(
            tuple(line.split("=$", 1)[0] for line in outputs),
            review.RESULT_FIELDS,
        )
        for var, allowed in (
            ("planResult", review.PLAN_RESULT_VALUES),
            ("reason", review.PLAN_REASON_VALUES),
            ("cleanup", review.CLEANUP_STATUS_VALUES),
            ("residue", review.RESIDUE_VALUES),
        ):
            actual = set(re.findall(rf"\${var}\s*=\s*'([^']+)'", main))
            self.assertTrue(actual <= set(allowed), (var, actual - set(allowed)))
        source = (ROOT / "tools" / "firewall_result_review.py").read_text(
            encoding="utf-8"
        )
        for forbidden in (
            "Get-Net", "New-Net", "Remove-Net", "Start-Process",
            "subprocess", "socket", "Invoke-Expression",
        ):
            self.assertNotIn(forbidden, source)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_wrapper_capture_with_harmless_stub_in_temp_dir(self):
        def stub(exit_code, data):
            lines = ["param([string]$AttemptId)"]
            for key in ("ATTEMPT_ID", "RULE_NAME"):
                if key == "ATTEMPT_ID":
                    lines.append('Write-Output "ATTEMPT_ID=$AttemptId"')
                else:
                    lines.append(
                        'Write-Output "RULE_NAME=' + review.RULE_PREFIX +
                        '$AttemptId"'
                    )
            for key in review.RESULT_FIELDS[2:]:
                lines.append(f'Write-Output "{key}={data[key]}"')
            lines.append(f"exit {exit_code}")
            return "\n".join(lines)

        cases = (
            ("success", 20, fields(CREATE_STARTED="True", PLAN_RESULT="ok",
                                   PLAN_REASON="none", CLEANUP_STATUS="ok",
                                   RESIDUE="false"), "success",
             "exit20_fields_match"),
            ("precreate", 21, fields(), "aborted_before_create",
             "exit21_aborted_before_create"),
            ("effective", 21, fields(
                CREATE_STARTED="True", PLAN_RESULT="aborted",
                PLAN_REASON="effective_not_confirmed",
                CLEANUP_STATUS="ok", RESIDUE="false",
            ), "effective_unconfirmed", "exit21_effective_not_confirmed"),
            ("cleanup", 22, fields(
                CREATE_STARTED="True", PLAN_RESULT="aborted",
                PLAN_REASON="rule_query_failed",
                CLEANUP_STATUS="cleanup_query_failed", RESIDUE="unknown",
            ), "cleanup_anomaly", "exit22_cleanup_anomaly"),
            ("unexpected", 7, fields(), "unknown", "exit_code_unexpected"),
        )
        with tempfile.TemporaryDirectory() as folder:
            for name, exit_code, data, classification, reason_code in cases:
                with self.subTest(name=name):
                    out = Path(folder) / (name + ".txt")
                    wrapped = review.build_capture_wrapper(
                        stub(exit_code, data), ATTEMPT, out
                    )
                    result = subprocess.run(
                        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                         wrapped],
                        capture_output=True, text=True, timeout=30,
                        creationflags=CREATE_NO_WINDOW,
                    )
                    self.assertEqual(result.returncode, exit_code)
                    self.assertTrue(out.is_file())
                    reviewed = review.review_result_file(
                        out, ATTEMPT, result.returncode
                    )
                    self.assertEqual(reviewed["classification"], classification)
                    self.assertEqual(reviewed["reason_code"], reason_code)
            # A file produced for another attempt is stale and must be unknown.
            out = Path(folder) / "success.txt"
            stale = review.review_result_file(out, OTHER_ATTEMPT, 20)
            self.assertEqual(stale["classification"], "unknown")
            self.assertEqual(stale["reason_code"], "stale_attempt")
            missing = review.review_result_file(
                Path(folder) / "missing.txt", ATTEMPT, 20
            )
            self.assertEqual(missing["classification"], "unknown")
            self.assertEqual(missing["reason_code"], "missing_output")


if __name__ == "__main__":
    unittest.main()
