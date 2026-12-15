"""Exercise only the two offline diagnostic functions, never the firewall plan."""
import itertools
import shutil
import subprocess
import unittest
from pathlib import Path

from tools import firewall_result_review as review

ROOT = Path(__file__).resolve().parents[1]
SHELL = shutil.which("powershell") or shutil.which("pwsh")
TOKEN = "a" * 32
HINTS = {20: "success", 121: "aborted_before_create",
         122: "effective_unconfirmed", 123: "aborted_after_create_cleaned"}


def reference(row):
    values = (TOKEN, review.RULE_PREFIX + TOKEN, *row)
    text = "".join(f"{k}={v}\n" for k, v in zip(review.RESULT_FIELDS, values))
    for code in (20, 21):
        result = review.review_result_text(text, TOKEN, code)
        for expected, hint in HINTS.items():
            if result["classification"] == hint:
                return f"{expected} {hint}"
    return "22 cleanup_or_unknown"


@unittest.skipUnless(SHELL, "PowerShell unavailable")
class CandidateTests(unittest.TestCase):
    def test_contract(self):
        doc = (ROOT / "docs" / "firewall_v2_candidate.md").read_text(encoding="utf-8")
        functions = doc.split("```powershell\n")[1].split("\n```")[0]
        rows = list(itertools.product(
            ("False", "True"), sorted(review.PLAN_RESULT_VALUES),
            sorted(review.PLAN_REASON_VALUES), sorted(review.CLEANUP_STATUS_VALUES),
            sorted(review.RESIDUE_VALUES)))
        script = "$ErrorActionPreference = 'Stop'\n" + functions + r"""
while ($null -ne ($line = [Console]::ReadLine())) {
    $a = $line.Split('|')
    $code = Get-PPDiagnosticCode ($a[0] -ceq 'True') $a[1] $a[2] $a[3] $a[4]
    $hint = Get-PPDiagnosticHint 'v2' $true $code
    Write-Output "$code $hint"
}
Get-PPDiagnosticHint 'v1' $true 21
Get-PPDiagnosticHint 'v1' $true 122
Get-PPDiagnosticHint 'v2' $true 21
Get-PPDiagnosticHint 'v2' $false 20
Get-PPDiagnosticHint 'v2' $true '20'
Get-PPDiagnosticHint 'V2' $true 20
Get-PPDiagnosticHint 'v2' $true 0
Get-PPDiagnosticCode 'False' 'ok' 'none' 'ok' 'false'
Get-PPDiagnosticCode $true 'ok' 'none' 'OK' 'false'
"""
        result = subprocess.run(
            [SHELL, "-NoProfile", "-NonInteractive", "-Command", script],
            input="".join("|".join(row) + "\n" for row in rows),
            capture_output=True, text=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), len(rows) + 9)
        for row, actual in zip(rows, lines):
            self.assertEqual(actual, reference(row), row)
        self.assertEqual(lines[len(rows):],
                         ["legacy_aborted_cleaned"] + ["unknown"] * 6 + ["22", "22"])
