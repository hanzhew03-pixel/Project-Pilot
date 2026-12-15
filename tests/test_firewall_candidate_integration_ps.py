"""Offline v1/v2 candidate integration regression using the existing in-memory PS stubs."""
from pathlib import Path
import tempfile
import unittest

from tests import test_firewall_temp_block_ps as ps_test
from tools import firewall_result_review as review

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = ps_test.POWERSHELL
TOKEN = ps_test.TOKEN
RULE_NAME = ps_test.RULE_NAME
SEVEN_FIELDS = tuple(review.RESULT_FIELDS)
CANDIDATE_DOC = ROOT / "docs" / "firewall_v2_integration_candidate.md"

OLD_EXIT_BLOCK = """$exitCode = 22
if ($createStarted -and $planResult -eq 'ok' -and $cleanup -eq 'ok' -and $residue -eq 'false') {
    $exitCode = 20
} elseif ($planResult -eq 'aborted' -and
    $cleanup -in @('ok', 'nothing_to_remove') -and $residue -eq 'false') {
    $exitCode = 21
}"""

CAPTURE_BLOCK = """Write-Output "STUB_CREATED=$($script:Created)"
Write-Output "STUB_REMOVE_ATTEMPTS=$($script:RemoveAttempts)"
Write-Output "STUB_LAST_ATTEMPT=$($script:LastRemoveAttempt)"
Write-Output "STUB_REMOVE_CALLS=$($script:RemoveCalls)"
Write-Output "STUB_LAST_REMOVED=$($script:LastRemoved)"
Write-Output "STUB_PERSISTENT_COUNT=$($script:Rules['PersistentStore'].Count)"
Write-Output "STUB_ACTIVE_COUNT=$($script:Rules['ActiveStore'].Count)"
"""

V1_HINTS = {
    "20": "success",
    "21": "legacy_aborted_cleaned",
    "22": "cleanup_or_unknown",
}
V2_HINTS = {
    "20": "success",
    "22": "cleanup_or_unknown",
    "121": "aborted_before_create",
    "122": "effective_unconfirmed",
    "123": "aborted_after_create_cleaned",
}


def load_candidate_blocks():
    import re

    text = CANDIDATE_DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\n(.*?)\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("candidate must contain three PowerShell blocks")
    return blocks


def extract_named_function(block, name):
    start = block.index("function " + name + " {")
    end = block.index("\n}", start) + 2
    return block[start:end]


def expected_fields(create, plan, reason, cleanup, residue):
    return {
        "ATTEMPT_ID": TOKEN,
        "RULE_NAME": RULE_NAME,
        "CREATE_STARTED": create,
        "PLAN_RESULT": plan,
        "PLAN_REASON": reason,
        "CLEANUP_STATUS": cleanup,
        "RESIDUE": residue,
    }


def build_main(version, root):
    if version == "v2":
        main = load_candidate_blocks()[1]
    else:
        _, main, _ = ps_test.load_blocks()
    main = main.replace(
        "'C:\\ProgramData\\ProjectPilot\\TempBlockAttempts'",
        ps_test.ps_quote(root),
    )
    if main.count("exit $exitCode") != 1:
        raise AssertionError("locked exit line not uniquely found")
    main = main.replace(
        "exit $exitCode", CAPTURE_BLOCK + "exit $exitCode"
    )
    return main


def build_child(version, root, setup):
    main = build_main(version, root)
    script = ps_test.STUBS + "\n$script:Token = " + ps_test.ps_quote(TOKEN) + "\n"
    script += "$script:RuleName = 'ProjectPilot.TempBlock.37016.' + $script:Token\n"
    script += "$script:DisplayName = 'Project Pilot temporary 37016 inbound block ' + $script:Token\n"
    script += "$script:Description = 'ProjectPilot.TempBlock.37016; owner=' + $script:Token\n"
    script += setup + "\n"
    script += "& {\n" + main + "\n} -AttemptId " + ps_test.ps_quote(TOKEN) + "\n"
    return script


def run_parent_candidate(child):
    functions = extract_named_function(
        load_candidate_blocks()[0], "Get-PPDiagnosticHint"
    )
    with tempfile.TemporaryDirectory(prefix="pp_candidate_parent_") as folder:
        child_path = Path(folder) / "child.ps1"
        child_path.write_text(child, encoding="utf-8")
        child_out = Path(folder) / "child.out"
        parent = r"""
$ErrorActionPreference = 'Stop'
$PSModuleAutoLoadingPreference = 'None'
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
Import-Module Microsoft.PowerShell.Management -ErrorAction Stop
""" + functions + r"""
function Get-PPOutcomeCode { param([int]$ExitCode) if ($ExitCode -in @(20, 21, 22)) { return $ExitCode }; return 22 }
$child = [IO.File]::ReadAllText("__CHILD_PATH__")
$childOut = "__CHILD_OUT_PATH__"
$exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$p = Start-Process -FilePath $exe -ArgumentList @('-NoProfile','-NonInteractive','-Command',$child) -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $childOut
if (Test-Path -LiteralPath $childOut) { Get-Content -LiteralPath $childOut -Encoding UTF8 | ForEach-Object { Write-Output $_ } }
$code = $p.ExitCode
Write-Output "CHILD_EXIT=$code"
Write-Output "LEGACY_OUTCOME=$(Get-PPOutcomeCode $code)"
Write-Output "HINT_V1=$(Get-PPDiagnosticHint 'v1' $true $code)"
Write-Output "HINT_V2=$(Get-PPDiagnosticHint 'v2' $true $code)"
Write-Output "CMDLEN=$($child.Length)"
Write-Output "PSVER=$($PSVersionTable.PSVersion.ToString())"
Write-Output "EDITION=$($PSVersionTable.PSEdition)"
"""
        parent = parent.replace(
            "__CHILD_PATH__", str(child_path).replace("\\", "\\\\")
        ).replace(
            "__CHILD_OUT_PATH__", str(child_out).replace("\\", "\\\\")
        )
        return ps_test.run_script(parent, env=ps_test.test_env())


def assert_remove_attempts(fields, scenario):
    attempts = 0 if scenario["name"] in ("precreate_abort", "ownership_guard") else 1
    if int(fields["STUB_REMOVE_ATTEMPTS"]) != attempts:
        raise AssertionError("unexpected number of removal attempts")
    if fields["STUB_LAST_ATTEMPT"] != (RULE_NAME if attempts else ""):
        raise AssertionError("unexpected removal target")


def stub_tuple(fields):
    return (
        int(fields["STUB_CREATED"]),
        int(fields["STUB_REMOVE_CALLS"]),
        fields.get("STUB_LAST_REMOVED", ""),
        int(fields["STUB_PERSISTENT_COUNT"]),
        int(fields["STUB_ACTIVE_COUNT"]),
    )


REMOVED_CLEAN = f"PersistentStore|{RULE_NAME}|0|0"
REMOVED_RESIDUE = f"PersistentStore|{RULE_NAME}|0|1"

SCENARIOS = (
    {
        "name": "normal",
        "setup": "",
        "v1_exit": "20",
        "v2_exit": "20",
        "v2_hint": "success",
        "fields": expected_fields("True", "ok", "none", "ok", "false"),
        "stub": (1, 1, RULE_NAME, 0, 0),
        "remove": REMOVED_CLEAN,
    },
    {
        "name": "precreate_abort",
        "setup": "$script:Udp = @([pscustomobject]@{LocalPort=37016})",
        "v1_exit": "21",
        "v2_exit": "121",
        "v2_hint": "aborted_before_create",
        "fields": expected_fields(
            "False", "aborted", "port_in_use", "nothing_to_remove", "false"
        ),
        "stub": (0, 0, "", 0, 0),
        "remove": None,
    },
    {
        "name": "full_unconfirmed",
        "setup": "$script:ActiveNotApplicable = $true",
        "v1_exit": "21",
        "v2_exit": "122",
        "v2_hint": "effective_unconfirmed",
        "fields": expected_fields(
            "True", "aborted", "effective_not_confirmed", "ok", "false"
        ),
        "stub": (1, 1, RULE_NAME, 0, 0),
        "remove": REMOVED_CLEAN,
    },
    {
        "name": "post_create_other_abort",
        "setup": "$script:CreateBadEffective = $true",
        "v1_exit": "21",
        "v2_exit": "123",
        "v2_hint": "aborted_after_create_cleaned",
        "fields": expected_fields(
            "True", "aborted", "effective_rule_mismatch", "ok", "false"
        ),
        "stub": (1, 1, RULE_NAME, 0, 0),
        "remove": REMOVED_CLEAN,
    },
    {
        "name": "cleanup_failure",
        "setup": "$script:RemoveFail = $true",
        "v1_exit": "22",
        "v2_exit": "22",
        "v2_hint": "cleanup_or_unknown",
        "fields": expected_fields(
            "True", "cleanup_failed", "none", "cleanup_failed", "unknown"
        ),
        "stub": (1, 0, "", 1, 1),
        "remove": None,
    },
    {
        "name": "residue",
        "setup": "$script:ResidueAfterRemove = $true",
        "v1_exit": "22",
        "v2_exit": "22",
        "v2_hint": "cleanup_or_unknown",
        "fields": expected_fields(
            "True", "cleanup_failed", "none", "residue", "true"
        ),
        "stub": (1, 1, RULE_NAME, 0, 1),
        "remove": REMOVED_RESIDUE,
    },
    {
        "name": "ownership_guard",
        "setup": "$script:CreateBadPersistent = $true",
        "v1_exit": "22",
        "v2_exit": "22",
        "v2_hint": "cleanup_or_unknown",
        "fields": expected_fields(
            "True", "aborted", "rule_mismatch", "persistent_mismatch", "unknown"
        ),
        "stub": (1, 0, "", 1, 1),
        "remove": None,
    },
)


def run_version(version, setup):
    with tempfile.TemporaryDirectory(prefix="pp_candidate_root_") as root:
        child = build_child(version, root, setup)
        result = run_parent_candidate(child)
    fields = ps_test.parse_fields(result.stdout)
    return result, fields


@unittest.skipUnless(
    POWERSHELL and Path(POWERSHELL).name.lower() == "powershell.exe",
    "Windows PowerShell 5.1 unavailable",
)
class CandidateIntegrationPowerShellTests(unittest.TestCase):
    def test_v1_v2_scenarios_only_split_abort_codes(self):
        for scenario in SCENARIOS:
            with self.subTest(name=scenario["name"]):
                for version in ("v1", "v2"):
                    with self.subTest(version=version):
                        result, fields = run_version(version, scenario["setup"])
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stderr, "")
                        self.assertNotIn("MISSING_STUB", result.stdout)
                        self.assertTrue(fields.get("PSVER", "").startswith("5.1."))
                        self.assertEqual(fields.get("EDITION"), "Desktop")
                        self.assertLess(int(fields["CMDLEN"]), 32767)
                        if version == "v1":
                            fields1 = fields
                            result1 = result
                        else:
                            fields2 = fields
                            result2 = result

                self.assertEqual(result1.returncode, 0, result1.stderr)
                self.assertEqual(result2.returncode, 0, result2.stderr)
                self.assertEqual(
                    fields1["CHILD_EXIT"], scenario["v1_exit"]
                )
                self.assertEqual(
                    fields2["CHILD_EXIT"], scenario["v2_exit"]
                )
                self.assertEqual(fields1["LEGACY_OUTCOME"], scenario["v1_exit"])
                expected_legacy_v2 = (
                    scenario["v2_exit"]
                    if scenario["v2_exit"] in ("20", "21", "22")
                    else "22"
                )
                self.assertEqual(fields2["LEGACY_OUTCOME"], expected_legacy_v2)
                self.assertEqual(
                    fields1["HINT_V1"], V1_HINTS[scenario["v1_exit"]]
                )
                expected_v1_as_v2 = V2_HINTS.get(scenario["v1_exit"], "unknown")
                self.assertEqual(fields1["HINT_V2"], expected_v1_as_v2)
                self.assertEqual(
                    fields2["HINT_V2"], scenario["v2_hint"]
                )
                expected_v2_as_v1 = V1_HINTS.get(scenario["v2_exit"], "unknown")
                self.assertEqual(fields2["HINT_V1"], expected_v2_as_v1)

                seven1 = {key: fields1.get(key) for key in SEVEN_FIELDS}
                seven2 = {key: fields2.get(key) for key in SEVEN_FIELDS}
                self.assertEqual(seven2, seven1)
                self.assertEqual(seven1, scenario["fields"])
                self.assertEqual(seven2, scenario["fields"])
                self.assertEqual(
                    fields1.get("PP_TEST_REMOVE"), scenario["remove"]
                )
                self.assertEqual(
                    fields2.get("PP_TEST_REMOVE"), scenario["remove"]
                )
                assert_remove_attempts(fields1, scenario)
                assert_remove_attempts(fields2, scenario)
                self.assertEqual(stub_tuple(fields2), stub_tuple(fields1))
                self.assertEqual(stub_tuple(fields1), scenario["stub"])
                self.assertEqual(
                    scenario["v1_exit"] == "21",
                    scenario["v2_exit"] in ("121", "122", "123"),
                )
                if scenario["v1_exit"] != "21":
                    self.assertEqual(scenario["v2_exit"], scenario["v1_exit"])

    def test_candidate_copy_uses_complete_stub_environment_only(self):
        with tempfile.TemporaryDirectory(prefix="pp_candidate_guard_") as root:
            script = build_child("v2", root, "")
        self.assertTrue(script.startswith(ps_test.STUBS))
        self.assertIn("$PSModuleAutoLoadingPreference = 'None'", script)
        self.assertIn("MISSING_STUB=", script)
        self.assertIn("function Get-PPDiagnosticCode", script)
        self.assertIn("$exitCode = Get-PPDiagnosticCode", script)
        self.assertNotIn(OLD_EXIT_BLOCK, script)
        for name in (
            "Get-NetUDPEndpoint", "Get-NetFirewallProfile", "Get-NetFirewallRule",
            "Get-NetFirewallPortFilter", "Get-NetFirewallApplicationFilter",
            "Get-NetFirewallServiceFilter", "Get-NetFirewallAddressFilter",
            "Get-NetFirewallInterfaceFilter", "Get-NetFirewallInterfaceTypeFilter",
            "New-NetFirewallRule", "Remove-NetFirewallRule", "Start-Sleep",
        ):
            self.assertIn("function " + name, script)


if __name__ == "__main__":
    unittest.main()
