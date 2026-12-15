import base64
import ipaddress
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from tests.firewall_temp_block_sim import (
    ADDRESSES,
    DESCRIPTION,
    DISPLAY_NAME,
    RULE_NAME,
    FakeFirewall,
    run_sim,
)

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
SIM = ROOT / "tests" / "firewall_temp_block_sim.py"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
requires_powershell = unittest.skipUnless(
    POWERSHELL, "PowerShell runtime unavailable"
)


def load_blocks():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected token, main and recovery blocks")
    return blocks[1], blocks[2]


def run_powershell(script):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=60,
        creationflags=CREATE_NO_WINDOW,
    )


def fake_rule(name=RULE_NAME, display="other", description="other"):
    return {"name": name, "display": display, "description": description}


class FirewallTempBlockPlanTests(unittest.TestCase):
    @requires_powershell
    def test_powershell_syntax_with_env(self):
        import os

        main, recovery = load_blocks()
        for name, code in (("main", main), ("recovery", recovery)):
            with self.subTest(name=name):
                env = os.environ.copy()
                env["PP_CODE"] = code
                result = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     "$t=$null;$e=$null;"
                     "[System.Management.Automation.Language.Parser]::ParseInput("
                     "$env:PP_CODE,[ref]$t,[ref]$e)|Out-Null;"
                     "if($e.Count -gt 0){$e|ForEach-Object{$_.Message};exit 1};"
                     "'SYNTAX_OK'"],
                    capture_output=True, text=True, timeout=60, env=env,
                    creationflags=CREATE_NO_WINDOW,
                )
                self.assertEqual(
                    result.returncode, 0, result.stdout + result.stderr
                )
                self.assertIn("SYNTAX_OK", result.stdout)

    @requires_powershell
    def test_address_boundaries(self):
        main, _ = load_blocks()
        start = main.index("$remoteAddresses = @(")
        end = main.index("\nfunction ConvertTo-PPBigInt")
        address_code = main[start:end]
        script = address_code + "\n" + "$remoteAddresses -join ','"
        result = run_powershell(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        values = [value.strip() for value in result.stdout.strip().split(",")]
        self.assertEqual(len(values), 136)
        self.assertNotIn("Any", values)
        self.assertFalse(any(value.startswith("127.") for value in values))
        self.assertNotIn("::1", values)
        ipv4 = [ipaddress.ip_network(value) for value in values
                if ":" not in value]
        ipv6 = [ipaddress.ip_network(value) for value in values
                if ":" in value]
        self.assertEqual(len(ipv4), 8)
        self.assertEqual(len(ipv6), 128)
        self.assertEqual(
            {str(net) for net in ipv4},
            {
                "0.0.0.0/2", "64.0.0.0/3", "96.0.0.0/4",
                "112.0.0.0/5", "120.0.0.0/6", "124.0.0.0/7",
                "126.0.0.0/8", "128.0.0.0/1",
            },
        )
        self.assertFalse(any(ipaddress.ip_address("127.0.0.1") in net
                             for net in ipv4))
        self.assertFalse(any(ipaddress.ip_address("::1") in net
                             for net in ipv6))
        self.assertTrue(any(ipaddress.ip_address("::") in net
                            for net in ipv6))
        self.assertTrue(any(ipaddress.ip_address("::2") in net
                            for net in ipv6))
        self.assertTrue(any(ipaddress.ip_address("8000::") in net
                            for net in ipv6))

    @requires_powershell
    def test_powershell_address_set_rejects_any_and_unknown(self):
        main, _ = load_blocks()
        start = main.index("function ConvertTo-PPBigInt")
        end = main.index("\nfunction Assert-PPDeadline")
        helpers = main[start:end]
        script = helpers + """
function Same-Set($a, $b) { return ((Get-PPMergedSet $a -join ',') -eq (Get-PPMergedSet $b -join ',')) }
Write-Output ('RANGE_EQ=' + (Same-Set @('0.0.0.0/2','64.0.0.0/3') @('0.0.0.0-95.255.255.255')))
Write-Output ('SPLIT_EQ=' + (Same-Set @('0.0.0.0/2') @('0.0.0.0/3','32.0.0.0/3')))
Write-Output ('V6_EQ=' + (Same-Set @('::2/127','::4/126') @('::2-::7')))
Write-Output ('LOOPBACK_DIFF=' + (-not (Same-Set @('0.0.0.0/2','64.0.0.0/3','96.0.0.0/4','112.0.0.0/5','120.0.0.0/6','124.0.0.0/7','126.0.0.0/8','128.0.0.0/1') @('0.0.0.0/1','128.0.0.0/1'))))
Write-Output ('GAP_DIFF=' + (-not (Same-Set @('0.0.0.0/2','64.0.0.0/3','128.0.0.0/1') @('0.0.0.0/2','64.0.0.0/3','96.0.0.0/4','112.0.0.0/5','120.0.0.0/6','124.0.0.0/7','126.0.0.0/8','128.0.0.0/1'))))
try { Get-PPMergedSet @('Any') | Out-Null; 'ANY_ACCEPTED' } catch { 'ANY_REJECTED' }
try { Get-PPMergedSet @('host.example') | Out-Null; 'UNKNOWN_ACCEPTED' } catch { 'UNKNOWN_REJECTED' }
"""
        result = run_powershell(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RANGE_EQ=True", result.stdout)
        self.assertIn("SPLIT_EQ=True", result.stdout)
        self.assertIn("V6_EQ=True", result.stdout)
        self.assertIn("LOOPBACK_DIFF=True", result.stdout)
        self.assertIn("GAP_DIFF=True", result.stdout)
        self.assertIn("ANY_REJECTED", result.stdout)
        self.assertIn("UNKNOWN_REJECTED", result.stdout)

    @requires_powershell
    def test_powershell_address_set_accepts_ipv4_mask_form(self):
        main, recovery = load_blocks()
        for label, code, marker in (
            ("main", main, "\nfunction Assert-PPDeadline"),
            ("recovery", recovery, "\nfunction Test-PPRecoveryRule"),
        ):
            with self.subTest(block=label):
                start = code.index("function ConvertTo-PPBigInt")
                end = code.index(marker)
                helpers = code[start:end]
                script = helpers + """
$a=@('0.0.0.0/192.0.0.0','64.0.0.0/224.0.0.0','96.0.0.0/240.0.0.0','112.0.0.0/248.0.0.0','120.0.0.0/252.0.0.0','124.0.0.0/254.0.0.0','126.0.0.0/255.0.0.0','128.0.0.0/128.0.0.0')
$b=@('0.0.0.0/2','64.0.0.0/3','96.0.0.0/4','112.0.0.0/5','120.0.0.0/6','124.0.0.0/7','126.0.0.0/8','128.0.0.0/1')
Write-Output ('MASK_EQ=' + ((@(Get-PPMergedSet $a) -join ',') -eq (@(Get-PPMergedSet $b) -join ',')))
$z1=@('0.0.0.0/0.0.0.0'); $z2=@('0.0.0.0/0')
Write-Output ('ZERO_EQ=' + ((@(Get-PPMergedSet $z1) -join ',') -eq (@(Get-PPMergedSet $z2) -join ',')))
$h1=@('192.168.1.10/255.255.255.255'); $h2=@('192.168.1.10/32')
Write-Output ('HOST32_EQ=' + ((@(Get-PPMergedSet $h1) -join ',') -eq (@(Get-PPMergedSet $h2) -join ',')))
foreach($bad in @('0.0.0.0/255.0.255.0','192.168.1.10/255.255.255.0','0.0.0.1/255.0.0.0','0.0.0.0/256.0.0.0','0.0.0.0/255.255.255','0.0.0.0/01.0.0.0')){
  try { Get-PPMergedSet @($bad) | Out-Null; Write-Output ('BAD_ACCEPTED=' + $bad) } catch { }
}
Write-Output 'BADMASKS_REJECTED'
"""
                result = run_powershell(script)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("MASK_EQ=True", result.stdout)
                self.assertIn("ZERO_EQ=True", result.stdout)
                self.assertIn("HOST32_EQ=True", result.stdout)
                self.assertIn("BADMASKS_REJECTED", result.stdout)
                self.assertNotIn("BAD_ACCEPTED", result.stdout)

    def test_main_and_recovery_address_helpers_aligned(self):
        main, recovery = load_blocks()
        main_helpers = main[
            main.index("function ConvertTo-PPBigInt"):
            main.index("\nfunction Assert-PPDeadline")
        ]
        recovery_helpers = recovery[
            recovery.index("function ConvertTo-PPBigInt"):
            recovery.index("\nfunction Test-PPRecoveryRule")
        ]
        self.assertEqual(main_helpers, recovery_helpers)

    def test_rule_contract_static(self):
        main, recovery = load_blocks()
        for marker in (
            "param([string]$AttemptId)", "-Direction Inbound", "-Action Block",
            "-Protocol UDP", "-LocalPort $port", "-Profile Any",
            "-RemoteAddress $remoteAddresses", "-PolicyStore $store",
            "-Name $ruleName", "finally",
            "Remove-NetFirewallRule -PolicyStore $store -Name $ruleName",
            "createStarted", "description", "CREATE_STARTED",
            "Test-PPRuleShape", "Get-PPIntervals", "Get-PPMergedSet",
            "Get-PPRuleRows", "rule_query_failed", "persistent_mismatch",
            "$recordRoot", "CreateNew", "attempt_record_failed",
            "invalid_attempt_id", "AllowLocalFirewallRules",
            "effective_not_confirmed", "EnforcementStatus -ne 'Full'",
        ):
            self.assertIn(marker, main)
        for forbidden in (
            "-RemoteAddress Any", "-Name *", "Remove-NetFirewallRule -DisplayName",
            "Set-NetFirewall", "Outbound", "Start-Process", "Read-Host",
            "Titanfall2.exe", "NorthstarLauncher.exe", "SilentlyContinue",
            "ConvertTo-PPNetwork", "Get-PPRemoteSet", "AllowLocalPolicyMerge",
            "PP_OWNER_TOKEN", "PP_ATTEMPT_RECORD", "PP_RECOVERY_APPLY",
        ):
            self.assertNotIn(forbidden, main)
            self.assertNotIn(forbidden, recovery)
        self.assertIn("param([string]$AttemptId, [switch]$Apply)", recovery)
        self.assertIn("Remove-NetFirewallRule -PolicyStore $store -Name $ruleName",
                      recovery)
        self.assertIn("Test-PPRecoveryRule", recovery)
        self.assertIn("read_only_verified", recovery)
        self.assertIn("record_invalid", recovery)
        self.assertNotIn("NotApplicable", main)
        self.assertIn("SilentlyContinue", DOC.read_text(encoding="utf-8"))

    def test_launcher_construction_static(self):
        blocks = re.findall(
            r"```powershell\r?\n(.*?)\r?\n```",
            DOC.read_text(encoding="utf-8"),
            re.S,
        )
        self.assertEqual(len(blocks), 3)
        launcher = blocks[0]
        for marker in (
            "function New-PPCommandText",
            "function Get-PPOutcomeCode",
            "$attemptId = [guid]::NewGuid().ToString('N')",
            "\\A[0-9a-f]{32}\\z", "$repo", "$lockedCommit",
            "$expectedBodySha256", "git -C $repo show", "$body", "$sha",
            "$recordRoot", "$commandText", "-Command", "-AttemptId",
            "$launchArgs", "# $p = Start-Process",
        ):
            self.assertIn(marker, launcher)
        self.assertNotIn("cmd.exe", launcher)
        self.assertNotIn("PP_OWNER_TOKEN", launcher)
        self.assertNotIn("PP_ATTEMPT_RECORD", launcher)
        self.assertNotIn("'-File'", launcher)

    def test_new_docs_and_tests_have_no_personal_absolute_path(self):
        for path in (
            DOC,
            ROOT / "tests" / "test_firewall_temp_block_plan.py",
            ROOT / "tests" / "test_firewall_temp_block_ps.py",
            ROOT / "tests" / "test_firewall_temp_block_launch.py",
        ):
            text = path.read_text(encoding="utf-8")
            marker = "C:" + "\\" + "Users" + "\\"
            self.assertNotIn(marker, text, str(path))
            self.assertNotIn("\\" + "Users" + "\\", text, str(path))

    def test_code_length_has_room(self):
        main, _ = load_blocks()
        exe = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        plain = '"' + exe + '" -NoProfile -Command "' + main + '"'
        self.assertLess(len(main), 16_000)
        self.assertLess(len(plain), 30_000)
        self.assertGreaterEqual(32767 - len(plain), 10_000)
        # The encoded form is intentionally not used: it exceeds the limit.
        encoded = base64.b64encode(
            main.encode("utf-16-le")
        ).decode("ascii")
        self.assertGreater(len(encoded), 32767)

    def test_output_is_fixed_and_redacted(self):
        main, _ = load_blocks()
        outputs = re.findall(r"Write-Output\s+\"([^\"]+)\"", main)
        for expected in (
            "ATTEMPT_ID=$AttemptId",
            "RULE_NAME=$ruleName",
            "CREATE_STARTED=$createStarted",
            "PLAN_RESULT=$planResult",
            "PLAN_REASON=$reason",
            "CLEANUP_STATUS=$cleanup",
            "RESIDUE=$residue",
        ):
            self.assertIn(expected, outputs)
        self.assertNotIn("$remoteAddresses", "\n".join(outputs))
        self.assertNotIn("$rule.Description", main)

    def test_simulation_has_no_system_calls(self):
        source = SIM.read_text(encoding="utf-8")
        for marker in (
            "subprocess", "socket", "os.system", "Popen",
            "Get-Net", "New-Net", "Remove-Net", "powershell",
            "Start-Process",
        ):
            self.assertNotIn(marker, source)

    def test_normal_flow(self):
        fw = FakeFirewall()
        result = run_sim(fw)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["reason"], "none")
        self.assertEqual(result["cleanup"], "ok")
        self.assertEqual(result["residue"], "false")
        self.assertEqual(fw.created, 1)
        self.assertEqual(fw.removed, [("PersistentStore", RULE_NAME)])
        self.assertFalse(fw.persistent)
        self.assertFalse(fw.active)

    def test_port_in_use(self):
        fw = FakeFirewall()
        fw.udp = [{"local_port": 37016}]
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "port_in_use")
        self.assertEqual(result["cleanup"], "nothing_to_remove")
        self.assertEqual(fw.created, 0)

    def test_name_conflict_does_not_delete(self):
        fw = FakeFirewall()
        existing = fake_rule()
        fw.persistent[RULE_NAME] = existing
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "name_conflict")
        self.assertEqual(result["cleanup"], "not_created")
        self.assertIn(RULE_NAME, fw.persistent)

    def test_residue_found_does_not_delete(self):
        fw = FakeFirewall()
        fw.persistent["other"] = fake_rule(
            name="other",
            display="Project Pilot temporary 37016 inbound block old",
            description="old",
        )
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "residue_found")
        self.assertEqual(result["cleanup"], "nothing_to_remove")
        self.assertIn("other", fw.persistent)

    def test_policy_unavailable(self):
        fw = FakeFirewall()
        fw.profiles_enabled = False
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "policy_unavailable")
        self.assertEqual(fw.created, 0)

    def test_partial_create_is_cleaned_by_exact_name(self):
        fw = FakeFirewall()
        fw.create_fail_after = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "create_failed")
        self.assertEqual(result["cleanup"], "ok")
        self.assertEqual(result["residue"], "false")
        self.assertFalse(fw.persistent)
        self.assertFalse(fw.active)
        self.assertEqual(fw.removed, [("PersistentStore", RULE_NAME)])

    def test_effective_only_attribute_change_is_cleaned(self):
        fw = FakeFirewall()
        fw.effective_bad = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "effective_rule_mismatch")
        self.assertEqual(result["cleanup"], "ok")
        self.assertFalse(fw.persistent)
        self.assertFalse(fw.active)

    def test_persistent_attribute_change_is_not_deleted(self):
        fw = FakeFirewall()
        fw.persistent_bad = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "rule_mismatch")
        self.assertEqual(result["cleanup"], "persistent_mismatch")
        self.assertIn(RULE_NAME, fw.persistent)

    def test_query_failure_precheck_aborts_and_cleanup_unknown(self):
        fw = FakeFirewall()
        fw.query_fail_precheck = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "rule_query_failed")
        self.assertEqual(result["cleanup"], "cleanup_query_failed")
        self.assertEqual(result["residue"], "unknown")
        self.assertEqual(fw.created, 0)

    def test_query_failure_after_create_keeps_rule_unknown(self):
        fw = FakeFirewall()
        fw.query_fail_after_create = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "rule_query_failed")
        self.assertEqual(result["cleanup"], "cleanup_query_failed")
        self.assertEqual(result["residue"], "unknown")
        self.assertIn(RULE_NAME, fw.persistent)

    def test_timeout_is_cleaned(self):
        fw = FakeFirewall()
        fw.clock_after_create = 61
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "timeout")
        self.assertEqual(result["cleanup"], "ok")
        self.assertFalse(fw.persistent)

    def test_cleanup_failure_reports_unknown(self):
        fw = FakeFirewall()
        fw.remove_fails = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "cleanup_failed")
        self.assertEqual(result["cleanup"], "cleanup_failed")
        self.assertEqual(result["residue"], "unknown")
        self.assertIn(RULE_NAME, fw.persistent)

    def test_residue_after_cleanup(self):
        fw = FakeFirewall()
        fw.residue_after_remove = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "cleanup_failed")
        self.assertEqual(result["cleanup"], "residue")
        self.assertEqual(result["residue"], "true")
        self.assertTrue(fw.active)

    def test_owner_mismatch_is_not_deleted(self):
        fw = FakeFirewall()
        fw.owner_mismatch = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "rule_mismatch")
        self.assertEqual(result["cleanup"], "persistent_mismatch")
        self.assertIn(RULE_NAME, fw.persistent)

    def test_active_store_missing_cleans_persistent(self):
        fw = FakeFirewall()
        fw.active_missing = True
        result = run_sim(fw)
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["reason"], "store_mismatch")
        self.assertEqual(result["cleanup"], "ok")
        self.assertFalse(fw.persistent)
        self.assertFalse(fw.active)

    def test_exact_removal_no_wildcards(self):
        fw = FakeFirewall()
        run_sim(fw)
        self.assertEqual(fw.removed, [("PersistentStore", RULE_NAME)])
        self.assertNotIn("*", fw.removed[0][1])

    def test_output_is_redacted(self):
        result = run_sim(FakeFirewall())
        self.assertEqual(
            set(result), {"status", "reason", "cleanup", "residue"}
        )
        dump = json.dumps(result)
        self.assertNotIn("addr-", dump)
        self.assertNotIn("SIMTOKEN", dump)


if __name__ == "__main__":
    unittest.main()
