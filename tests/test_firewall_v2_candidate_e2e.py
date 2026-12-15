import base64
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests import test_firewall_v2_candidate as candidate_test

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_v2_candidate.md"
POWERSHELL_51 = shutil.which("powershell")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

SUCCESS = ("True", "ok", "none", "ok", "false")
PRECREATE = ("False", "aborted", "port_in_use", "nothing_to_remove", "false")
EFFECTIVE = ("True", "aborted", "effective_not_confirmed", "ok", "false")
POST_OTHER = ("True", "aborted", "effective_rule_mismatch", "ok", "false")
CLEANUP = ("True", "aborted", "rule_query_failed",
           "cleanup_query_failed", "unknown")
RESIDUE = ("True", "aborted", "rule_query_failed", "residue", "true")
CONTRADICTION = ("True", "aborted", "port_in_use", "persistent_missing",
                 "unknown")


def load_candidate_functions():
    text = DOC.read_text(encoding="utf-8")
    return text.split("```powershell\n")[1].split("\n```")[0]


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def build_child_command(functions, row):
    started = "$true" if row[0] == "True" else "$false"
    values = " ".join([started] + [ps_quote(value) for value in row[1:]])
    return (
        "$ErrorActionPreference = 'Stop'\n" + functions + "\n" +
        "$code = Get-PPDiagnosticCode " + values + "\n" +
        "exit $code\n"
    )


def run_parent_candidate(child_command, version, completed, cwd):
    functions = load_candidate_functions()
    encoded = base64.b64encode(child_command.encode("utf-8")).decode("ascii")
    completed_text = "$true" if completed else "$false"
    parent = (
        "$ErrorActionPreference = 'Stop'\n" + functions + "\n" +
        "$child = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(" +
        ps_quote(encoded) + "))\n" +
        "$exe = Join-Path $env:SystemRoot "
        "'System32\\WindowsPowerShell\\v1.0\\powershell.exe'\n" +
        "$p = Start-Process -FilePath $exe -ArgumentList "
        "@('-NoProfile','-NonInteractive','-Command',$child) "
        "-WindowStyle Hidden -PassThru -Wait\n" +
        "$hint = Get-PPDiagnosticHint " + ps_quote(version) + " " +
        completed_text + " $p.ExitCode\n" +
        "Write-Output ('CHILD_EXIT=' + $p.ExitCode)\n" +
        "Write-Output ('HINT=' + $hint)\n" +
        "Write-Output ('PSVER=' + $PSVersionTable.PSVersion.ToString())\n" +
        "Write-Output ('EDITION=' + $PSVersionTable.PSEdition)\n"
    )
    return subprocess.run(
        [POWERSHELL_51, "-NoProfile", "-NonInteractive", "-Command", parent],
        cwd=str(cwd), capture_output=True, text=True, timeout=60,
        creationflags=CREATE_NO_WINDOW,
    )


def parse_fields(stdout):
    data = {}
    for line in stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    return data


@unittest.skipUnless(
    POWERSHELL_51 and Path(POWERSHELL_51).name.lower() == "powershell.exe",
    "Windows PowerShell 5.1 unavailable",
)
class CandidateWindowsEndToEndTests(unittest.TestCase):
    def test_candidate_child_computation_and_parent_hint(self):
        functions = load_candidate_functions()
        cases = (
            ("success", SUCCESS, "v2", True, "success"),
            ("precreate", PRECREATE, "v2", True, "aborted_before_create"),
            ("effective", EFFECTIVE, "v2", True, "effective_unconfirmed"),
            ("post_other", POST_OTHER, "v2", True,
             "aborted_after_create_cleaned"),
            ("cleanup", CLEANUP, "v2", True, "cleanup_or_unknown"),
            ("residue", RESIDUE, "v2", True, "cleanup_or_unknown"),
            ("contradiction", CONTRADICTION, "v2", True,
             "cleanup_or_unknown"),
            ("v1_effective_mismatch", EFFECTIVE, "v1", True, "unknown"),
            ("v1_precreate_mismatch", PRECREATE, "v1", True, "unknown"),
            ("v1_post_other_mismatch", POST_OTHER, "v1", True, "unknown"),
            ("v3_success_version_mismatch", SUCCESS, "v3", True, "unknown"),
            ("v2_success_incomplete", SUCCESS, "v2", False, "unknown"),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            for name, row, version, completed, hint in cases:
                with self.subTest(name=name):
                    reference_code, _ = candidate_test.reference(row).split()
                    expected_code = int(reference_code)
                    child = build_child_command(functions, row)
                    self.assertTrue(child.rstrip().endswith("exit $code"))
                    self.assertNotIn(f"exit {expected_code}", child)
                    result = run_parent_candidate(
                        child, version, completed, temp_dir
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, "")
                    fields = parse_fields(result.stdout)
                    self.assertEqual(fields.get("CHILD_EXIT"),
                                     str(expected_code))
                    self.assertEqual(fields.get("HINT"), hint)
                    self.assertTrue(fields.get("PSVER", "").startswith("5.1."))
                    self.assertEqual(fields.get("EDITION"), "Desktop")
                    self.assertEqual(list(Path(temp_dir).iterdir()), [])
            with self.subTest(name="v1_success_still_success"):
                child = build_child_command(functions, SUCCESS)
                result = run_parent_candidate(child, "v1", True, temp_dir)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["CHILD_EXIT"], "20")
                self.assertEqual(fields["HINT"], "success")
            with self.subTest(name="v1_cleanup_still_cleanup_or_unknown"):
                child = build_child_command(functions, CLEANUP)
                result = run_parent_candidate(child, "v1", True, temp_dir)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["CHILD_EXIT"], "22")
                self.assertEqual(fields["HINT"], "cleanup_or_unknown")

    def test_candidate_hint_version_mismatch_old_21(self):
        functions = load_candidate_functions()
        lines = [
            "Write-Output ('V1_21=' + (Get-PPDiagnosticHint 'v1' $true 21))",
            "Write-Output ('V2_21=' + (Get-PPDiagnosticHint 'v2' $true 21))",
            "Write-Output ('V1_121=' + (Get-PPDiagnosticHint 'v1' $true 121))",
            "Write-Output ('V1_122=' + (Get-PPDiagnosticHint 'v1' $true 122))",
            "Write-Output ('V1_123=' + (Get-PPDiagnosticHint 'v1' $true 123))",
            "Write-Output ('V2_121=' + (Get-PPDiagnosticHint 'v2' $true 121))",
            "Write-Output ('V2_122=' + (Get-PPDiagnosticHint 'v2' $true 122))",
            "Write-Output ('V2_123=' + (Get-PPDiagnosticHint 'v2' $true 123))",
            "Write-Output ('V3_20=' + (Get-PPDiagnosticHint 'v3' $true 20))",
            "Write-Output ('V2_INCOMPLETE=' + (Get-PPDiagnosticHint 'v2' $false 20))",
        ]
        script = "$ErrorActionPreference = 'Stop'\n" + functions + "\n" + "\n".join(lines)
        result = subprocess.run(
            [POWERSHELL_51, "-NoProfile", "-NonInteractive", "-Command",
             script],
            capture_output=True, text=True, timeout=60,
            creationflags=CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        fields = parse_fields(result.stdout)
        self.assertEqual(fields["V1_21"], "legacy_aborted_cleaned")
        self.assertEqual(fields["V2_21"], "unknown")
        self.assertEqual(fields["V1_121"], "unknown")
        self.assertEqual(fields["V1_122"], "unknown")
        self.assertEqual(fields["V1_123"], "unknown")
        self.assertEqual(fields["V2_121"], "aborted_before_create")
        self.assertEqual(fields["V2_122"], "effective_unconfirmed")
        self.assertEqual(fields["V2_123"], "aborted_after_create_cleaned")
        self.assertEqual(fields["V3_20"], "unknown")
        self.assertEqual(fields["V2_INCOMPLETE"], "unknown")


if __name__ == "__main__":
    unittest.main()
