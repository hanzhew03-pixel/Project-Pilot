import json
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
        )
        for text, exit_code, reason_code in cases:
            with self.subTest(text=text, exit_code=exit_code):
                self.assert_classification(
                    text, exit_code, "unknown", reason_code
                )
        result = review.review_result_text(render(data), "bad", 21)
        self.assertEqual(result["classification"], "unknown")
        self.assertEqual(result["reason_code"], "invalid_expected_attempt")

    def test_phase_reason_cleanup_control_flow_conflicts(self):
        pre_only = (
            "port_check_failed", "port_in_use", "address_list_invalid",
            "policy_unavailable", "name_conflict", "residue_found",
            "attempt_record_failed",
        )
        post_only = (
            "create_failed", "store_mismatch", "rule_mismatch",
            "effective_rule_mismatch", "effective_not_confirmed",
        )
        both_phase = ("rule_query_failed", "timeout", "unexpected_failure")

        for reason in pre_only:
            with self.subTest(kind="pre_only_with_created", reason=reason):
                data = fields(
                    CREATE_STARTED="True", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS="persistent_missing",
                    RESIDUE="unknown",
                )
                result = review.review_result_text(render(data), ATTEMPT, 22)
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")
                self.assertIsNone(result["fields"])
            with self.subTest(kind="pre_only_cleanup_ok", reason=reason):
                data = fields(
                    CREATE_STARTED="True", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS="ok", RESIDUE="false",
                )
                result = review.review_result_text(render(data), ATTEMPT, 21)
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")
                self.assertIsNone(result["fields"])

        conflict_examples = (
            ("port_in_use", "persistent_missing", "unknown", 22),
            ("attempt_record_failed", "residue", "true", 22),
        )
        for reason, cleanup, residue, exit_code in conflict_examples:
            with self.subTest(reason=reason, cleanup=cleanup):
                data = fields(
                    CREATE_STARTED="True", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS=cleanup,
                    RESIDUE=residue,
                )
                result = review.review_result_text(
                    render(data), ATTEMPT, exit_code
                )
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")
                self.assertIsNone(result["fields"])

        for reason in post_only:
            with self.subTest(kind="post_only_without_create", reason=reason):
                data = fields(
                    CREATE_STARTED="False", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS="nothing_to_remove",
                    RESIDUE="false",
                )
                result = review.review_result_text(render(data), ATTEMPT, 21)
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")
                self.assertIsNone(result["fields"])

        for reason in both_phase:
            with self.subTest(kind="both_precreate", reason=reason):
                data = fields(
                    CREATE_STARTED="False", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS="nothing_to_remove",
                    RESIDUE="false",
                )
                self.assert_classification(
                    render(data), 21, "aborted_before_create",
                    "exit21_aborted_before_create",
                )
            with self.subTest(kind="both_postcreate", reason=reason):
                data = fields(
                    CREATE_STARTED="True", PLAN_RESULT="aborted",
                    PLAN_REASON=reason, CLEANUP_STATUS="ok",
                    RESIDUE="false",
                )
                self.assert_classification(
                    render(data), 21, "aborted_after_create_cleaned",
                    "exit21_aborted_after_create_cleaned",
                )

        for cleanup in ("persistent_missing", "residue", "ok"):
            with self.subTest(kind="precreate_bad_cleanup", cleanup=cleanup):
                data = fields(
                    CREATE_STARTED="False", PLAN_RESULT="aborted",
                    PLAN_REASON="port_in_use", CLEANUP_STATUS=cleanup,
                    RESIDUE="true" if cleanup == "residue" else
                    ("false" if cleanup == "ok" else "unknown"),
                )
                result = review.review_result_text(
                    render(data), ATTEMPT, 21 if cleanup == "ok" else 22
                )
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")
        for cleanup, residue in (
            ("nothing_to_remove", "false"), ("not_created", "unknown"),
            ("not_run", "unknown"),
        ):
            with self.subTest(kind="postcreate_bad_cleanup", cleanup=cleanup):
                data = fields(
                    CREATE_STARTED="True", PLAN_RESULT="aborted",
                    PLAN_REASON="rule_query_failed", CLEANUP_STATUS=cleanup,
                    RESIDUE=residue,
                )
                result = review.review_result_text(
                    render(data), ATTEMPT, 21 if cleanup == "nothing_to_remove"
                    else 22
                )
                self.assertEqual(result["classification"], "unknown")
                self.assertEqual(result["reason_code"], "invalid_combination")

    def test_non_integer_exit_codes_are_sanitized_and_serializable(self):
        class Unserializable:
            def __str__(self):
                raise AssertionError("must not stringify")

            def __repr__(self):
                raise AssertionError("must not repr")

            def __eq__(self, other):
                raise AssertionError("must not compare")

        bad_exits = ("private-demo", True, False, None, 21.0, [], {},
                     object(), Unserializable())
        data = fields(CREATE_STARTED="True", PLAN_RESULT="ok",
                      PLAN_REASON="none", CLEANUP_STATUS="ok",
                      RESIDUE="false")
        text = render(data)
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing.txt"
            invalid_bytes = b"\xff\xfe"
            for exit_code in bad_exits:
                with self.subTest(exit_code=type(exit_code).__name__):
                    results = (
                        review.review_result_text(text, ATTEMPT, exit_code),
                        review.review_result_text("", ATTEMPT, exit_code),
                        review.review_result_text(text, "bad", exit_code),
                        review.review_result_bytes(
                            invalid_bytes, ATTEMPT, exit_code
                        ),
                        review.review_result_file(missing, ATTEMPT, exit_code),
                        review.review_result_file(
                            object(), ATTEMPT, exit_code
                        ),
                    )
                    for result in results:
                        self.assertEqual(result["classification"], "unknown")
                        self.assertIsNone(result["fields"])
                        self.assertIsNone(result["exit_code"])
                        json.dumps(result)
                        self.assertIn(result["reason_code"], review.REASON_CODES)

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

    def test_capture_slots_are_not_reexpanded(self):
        path = "test/__PP_INNER_BODY__/O'Brien/result.txt"
        body = "Write-Output '__PP_CAPTURE_PATH__'"
        wrapper = review.build_exclusive_capture_wrapper(body, ATTEMPT, path)
        self.assertIn("::Open('test/__PP_INNER_BODY__/O''Brien/result.txt',", wrapper)
        self.assertEqual(wrapper.count(body), 1)

    def test_null_in_capture_path(self):
        path = "test\x00demo"
        result = review.review_result_file(path, ATTEMPT, 21)
        self.assertEqual(result["classification"], "unknown")
        self.assertIsNone(result["fields"])
        with self.assertRaises(ValueError):
            review.build_exclusive_capture_wrapper("exit 7", ATTEMPT, path)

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
    def test_exclusive_wrapper_capture_with_harmless_stub_in_temp_dir(self):
        def stub(exit_code, data, marker=None):
            lines = ["param([string]$AttemptId)"]
            if marker is not None:
                escaped_marker = str(marker).replace("'", "''")
                lines.append(
                    "[IO.File]::WriteAllText('" + escaped_marker + "', 'ran')"
                )
            lines.append('Write-Output "ATTEMPT_ID=$AttemptId"')
            lines.append(
                'Write-Output "RULE_NAME=' + review.RULE_PREFIX + '$AttemptId"'
            )
            for key in review.RESULT_FIELDS[2:]:
                lines.append(f'Write-Output "{key}={data[key]}"')
            lines.append(f"exit {exit_code}")
            return "\n".join(lines)

        def run_wrapper(body, out):
            wrapped = review.build_exclusive_capture_wrapper(
                body, ATTEMPT, out
            )
            return subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                 wrapped],
                capture_output=True, text=True, timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )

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
            folder = Path(folder)
            marker = folder / "body-ran.marker"
            for name, exit_code, data, classification, reason_code in cases:
                with self.subTest(name=name):
                    out = folder / (name + ".txt")
                    result = run_wrapper(
                        stub(exit_code, data, marker), out
                    )
                    self.assertEqual(result.returncode, exit_code)
                    self.assertTrue(out.is_file())
                    reviewed = review.review_result_file(
                        out, ATTEMPT, result.returncode
                    )
                    self.assertEqual(reviewed["classification"], classification)
                    self.assertEqual(reviewed["reason_code"], reason_code)
            marker.unlink(missing_ok=True)

            # Existing target: unchanged, exclusive create fails before body.
            existing = folder / "existing.txt"
            old_bytes = render(fields(ATTEMPT_ID=OTHER_ATTEMPT)).encode("utf-8")
            existing.write_bytes(old_bytes)
            result = run_wrapper(stub(20, fields(
                CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
                CLEANUP_STATUS="ok", RESIDUE="false",
            ), marker), existing)
            self.assertEqual(result.returncode, 90)
            self.assertEqual(existing.read_bytes(), old_bytes)
            self.assertFalse(marker.exists())
            stale = review.review_result_file(existing, ATTEMPT, result.returncode)
            self.assertEqual(stale["classification"], "unknown")
            self.assertEqual(stale["reason_code"], "exit_code_unexpected")
            stale_as_success = review.review_result_file(existing, ATTEMPT, 20)
            self.assertEqual(stale_as_success["classification"], "unknown")
            self.assertEqual(stale_as_success["reason_code"], "stale_attempt")

            # Missing destination directory: open failure before body.
            missing_dir_out = folder / "missing-dir" / "out.txt"
            result = run_wrapper(stub(20, fields(
                CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
                CLEANUP_STATUS="ok", RESIDUE="false",
            ), marker), missing_dir_out)
            self.assertEqual(result.returncode, 90)
            self.assertFalse(marker.exists())
            self.assertFalse(missing_dir_out.exists())
            missing_review = review.review_result_file(
                missing_dir_out, ATTEMPT, 20
            )
            self.assertEqual(missing_review["classification"], "unknown")
            self.assertEqual(missing_review["reason_code"], "missing_output")

            # Truncated/partial capture is unknown, never accepted.
            truncated = folder / "truncated.txt"
            full_text = render(fields(
                CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
                CLEANUP_STATUS="ok", RESIDUE="false",
            ))
            truncated.write_text(
                "\n".join(full_text.splitlines()[:3]) + "\n",
                encoding="utf-8",
            )
            partial_review = review.review_result_file(
                truncated, ATTEMPT, 20
            )
            self.assertEqual(partial_review["classification"], "unknown")
            self.assertEqual(partial_review["reason_code"], "missing_field")

            # A capture produced for another attempt is stale and unknown.
            out = folder / "success.txt"
            stale = review.review_result_file(out, OTHER_ATTEMPT, 20)
            self.assertEqual(stale["classification"], "unknown")
            self.assertEqual(stale["reason_code"], "stale_attempt")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_windows_literal_placeholders_and_quote_path_stub_runs_once(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target_dir = root / "__PP_INNER_BODY__" / "O'Brien" / "__PP_CAPTURE_PATH__"
            target_dir.mkdir(parents=True)
            capture = target_dir / "result.txt"
            marker = root / "body-marker.txt"
            marker_ps = str(marker).replace("'", "''")
            data = fields(
                CREATE_STARTED="True", PLAN_RESULT="aborted",
                PLAN_REASON="effective_not_confirmed",
                CLEANUP_STATUS="ok", RESIDUE="false",
            )
            lines = [
                "param([string]$AttemptId)",
                "[IO.File]::AppendAllText('" + marker_ps +
                "', '__PP_CAPTURE_PATH__|__PP_INNER_BODY__|ran' + [Environment]::NewLine)",
                'Write-Output "ATTEMPT_ID=$AttemptId"',
                'Write-Output "RULE_NAME=' + review.RULE_PREFIX + '$AttemptId"',
            ]
            for key in review.RESULT_FIELDS[2:]:
                lines.append(f'Write-Output "{key}={data[key]}"')
            lines.append("exit 21")
            body = "\n".join(lines)
            wrapper = review.build_exclusive_capture_wrapper(
                body, ATTEMPT, capture
            )
            self.assertIn("O''Brien", wrapper)
            self.assertIn("__PP_INNER_BODY__", wrapper)
            self.assertIn("__PP_CAPTURE_PATH__", wrapper)
            result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                 wrapper],
                capture_output=True, text=True, timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
            self.assertEqual(result.returncode, 21, result.stderr)
            self.assertTrue(capture.is_file())
            self.assertEqual(capture.parent, target_dir)
            marker_lines = marker.read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                marker_lines, ["__PP_CAPTURE_PATH__|__PP_INNER_BODY__|ran"]
            )
            reviewed = review.review_result_file(capture, ATTEMPT, 21)
            self.assertEqual(reviewed["classification"], "effective_unconfirmed")
            self.assertEqual(
                reviewed["reason_code"], "exit21_effective_not_confirmed"
            )
            captured = capture.read_text(encoding="utf-8").splitlines()
            self.assertIn("PLAN_REASON=effective_not_confirmed", captured)
            self.assertEqual(
                sum(1 for line in captured if line.startswith("ATTEMPT_ID=")),
                1,
            )

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_simulated_write_or_flush_failure_exit91_stays_unknown(self):
        def stub(marker):
            marker_ps = str(marker).replace("'", "''")
            data = fields(
                CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
                CLEANUP_STATUS="ok", RESIDUE="false",
            )
            lines = [
                "param([string]$AttemptId)",
                "[IO.File]::AppendAllText('" + marker_ps +
                "', 'ran' + [Environment]::NewLine)",
                'Write-Output "ATTEMPT_ID=$AttemptId"',
                'Write-Output "RULE_NAME=' + review.RULE_PREFIX + '$AttemptId"',
            ]
            for key in review.RESULT_FIELDS[2:]:
                lines.append(f'Write-Output "{key}={data[key]}"')
            lines.append("exit 20")
            return "\n".join(lines)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            marker = root / "marker.txt"
            body = stub(marker)

            write_capture = root / "write-fail.txt"
            write_wrapper = review.build_exclusive_capture_wrapper(
                body, ATTEMPT, write_capture
            ).replace(
                "$stream.Write($bytes, 0, $bytes.Length)",
                "throw 'simulated write failure'",
            )
            write_result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                 write_wrapper],
                capture_output=True, text=True, timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
            self.assertEqual(write_result.returncode, 91)
            self.assertEqual(marker.read_text(encoding="utf-8").splitlines(), ["ran"])
            write_review = review.review_result_file(
                write_capture, ATTEMPT, write_result.returncode
            )
            self.assertEqual(write_review["classification"], "unknown")
            self.assertEqual(write_review["reason_code"], "exit_code_unexpected")
            self.assertIsNone(write_review["fields"])

            marker.unlink()
            flush_capture = root / "flush-fail.txt"
            flush_wrapper = review.build_exclusive_capture_wrapper(
                body, ATTEMPT, flush_capture
            ).replace(
                "$stream.Flush($true)",
                "$stream.Flush($true); throw 'simulated flush failure'",
            )
            flush_result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                 flush_wrapper],
                capture_output=True, text=True, timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
            self.assertEqual(flush_result.returncode, 91)
            self.assertEqual(marker.read_text(encoding="utf-8").splitlines(), ["ran"])
            # File content can look complete, but wrapper exit 91 must win.
            complete_text = flush_capture.read_text(encoding="utf-8")
            looks_success = review.review_result_text(complete_text, ATTEMPT, 20)
            self.assertEqual(looks_success["classification"], "success")
            flush_review = review.review_result_file(
                flush_capture, ATTEMPT, flush_result.returncode
            )
            self.assertEqual(flush_review["classification"], "unknown")
            self.assertEqual(flush_review["reason_code"], "exit_code_unexpected")
            self.assertIsNone(flush_review["fields"])

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_same_attempt_old_success_file_not_trusted_on_exclusive_failure_90(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            capture = root / "capture.txt"
            marker = root / "marker.txt"
            old_success = fields(
                CREATE_STARTED="True", PLAN_RESULT="ok", PLAN_REASON="none",
                CLEANUP_STATUS="ok", RESIDUE="false",
            )
            old_bytes = render(old_success).encode("utf-8")
            capture.write_bytes(old_bytes)
            marker_ps = str(marker).replace("'", "''")
            body = "\n".join([
                "param([string]$AttemptId)",
                "[IO.File]::AppendAllText('" + marker_ps + "', 'ran')",
                'Write-Output "ATTEMPT_ID=$AttemptId"',
                'Write-Output "RULE_NAME=' + review.RULE_PREFIX + '$AttemptId"',
                'Write-Output "CREATE_STARTED=True"',
                'Write-Output "PLAN_RESULT=ok"',
                'Write-Output "PLAN_REASON=none"',
                'Write-Output "CLEANUP_STATUS=ok"',
                'Write-Output "RESIDUE=false"',
                "exit 20",
            ])
            wrapper = review.build_exclusive_capture_wrapper(
                body, ATTEMPT, capture
            )
            result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                 wrapper],
                capture_output=True, text=True, timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
            self.assertEqual(result.returncode, 90)
            self.assertEqual(capture.read_bytes(), old_bytes)
            self.assertFalse(marker.exists())
            reviewed = review.review_result_file(
                capture, ATTEMPT, result.returncode
            )
            self.assertEqual(reviewed["classification"], "unknown")
            self.assertEqual(reviewed["reason_code"], "exit_code_unexpected")
            self.assertIsNone(reviewed["fields"])


if __name__ == "__main__":
    unittest.main()
