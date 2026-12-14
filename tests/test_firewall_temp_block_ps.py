import ipaddress
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
TOKEN = "0123456789abcdef0123456789abcdef"
RULE_NAME = "ProjectPilot.TempBlock.37016." + TOKEN
DISPLAY_NAME = "Project Pilot temporary 37016 inbound block " + TOKEN
DESCRIPTION = "ProjectPilot.TempBlock.37016; owner=" + TOKEN


def load_blocks():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected token, main and recovery blocks")
    return blocks[1], blocks[2]


def address_list():
    values = [
        "0.0.0.0/2", "64.0.0.0/3", "96.0.0.0/4", "112.0.0.0/5",
        "120.0.0.0/6", "124.0.0.0/7", "126.0.0.0/8", "128.0.0.0/1",
        "::/128",
    ]
    values += [
        str(ipaddress.IPv6Network((2 ** k, 128 - k)))
        for k in range(1, 127)
    ]
    values.append("8000::/1")
    return values


STUBS = r"""
$PSModuleAutoLoadingPreference = 'None'
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
$ErrorActionPreference = 'Stop'
$script:Token = 'TOKEN_VALUE'
$script:RuleName = 'ProjectPilot.TempBlock.37016.' + $script:Token
$script:DisplayName = 'Project Pilot temporary 37016 inbound block ' + $script:Token
$script:Description = 'ProjectPilot.TempBlock.37016; owner=' + $script:Token
$script:Rules = @{ PersistentStore = [ordered]@{}; ActiveStore = [ordered]@{} }
$script:Udp = @()
$script:ProfileFail = $false
$script:RuleQueryFail = $false
$script:RuleQueryFailAfterCreate = $false
$script:ActiveQueryFail = $false
$script:PortFail = $false
$script:CreateFailBefore = $false
$script:CreateFailAfter = $false
$script:CreateBadPersistent = $false
$script:CreateBadEffective = $false
$script:ActiveMissing = $false
$script:RemoveFail = $false
$script:ResidueAfterRemove = $false
$script:Created = 0
$script:SeedRemote = @()
function New-FakeRule { param($Name,$DisplayName,$Description,$Protocol='UDP',$LocalPort='37016',$RemoteAddress=$null,$LocalAddress='Any') $remote=@($RemoteAddress); if($null -eq $RemoteAddress){$remote=@($script:SeedRemote)}; return [pscustomobject]@{ Name=$Name; DisplayName=$DisplayName; Description=$Description; Direction='Inbound'; Action='Block'; Enabled='True'; Profile='Any'; Filters=@{ Port=[pscustomobject]@{Protocol=$Protocol;LocalPort=@($LocalPort);RemotePort=@('Any')}; App=[pscustomobject]@{Program='Any'}; Svc=[pscustomobject]@{Service='Any'}; Addr=[pscustomobject]@{LocalAddress=@($LocalAddress);RemoteAddress=$remote}; Iface=[pscustomobject]@{InterfaceAlias=@('Any')}; IfType=[pscustomobject]@{InterfaceType=@('Any')} } } }
function Get-NetUDPEndpoint { param($LocalPort) if($script:PortFail){throw 'q'}; return @($script:Udp) }
function Get-NetFirewallProfile { param($PolicyStore) if($script:ProfileFail){throw 'q'}; return @([pscustomobject]@{Name='Domain';Enabled='True'},[pscustomobject]@{Name='Private';Enabled='True'},[pscustomobject]@{Name='Public';Enabled='True'}) }
function Get-NetFirewallRule { param($PolicyStore) if($script:RuleQueryFail){throw 'q'}; if($script:RuleQueryFailAfterCreate -and $script:Created -gt 0){throw 'q'}; if($PolicyStore -eq 'ActiveStore' -and $script:ActiveQueryFail){throw 'q'}; return @($script:Rules[$PolicyStore].Values) }
function Get-NetFirewallPortFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Port }
function Get-NetFirewallApplicationFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.App }
function Get-NetFirewallServiceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Svc }
function Get-NetFirewallAddressFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Addr }
function Get-NetFirewallInterfaceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Iface }
function Get-NetFirewallInterfaceTypeFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.IfType }
function New-NetFirewallRule { param($PolicyStore,$Name,$DisplayName,$Description,$Direction,$Action,$Protocol,$LocalPort,$RemoteAddress,$Profile,$Enabled) if($script:CreateFailBefore){throw 'q'}; $rule=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $RemoteAddress; $script:Rules[$PolicyStore][$Name]=$rule; if(-not $script:ActiveMissing){$script:Rules['ActiveStore'][$Name]=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $RemoteAddress}; $script:Created++; if($script:CreateBadPersistent){$script:Rules[$PolicyStore][$Name].Filters.Addr.RemoteAddress=@($RemoteAddress | Select-Object -First 135)}; if($script:CreateBadEffective){$script:Rules['ActiveStore'][$Name].Filters.Port.Protocol='TCP'}; if($script:CreateFailAfter){throw 'q'}; return $rule }
function Remove-NetFirewallRule { param($PolicyStore,$Name) if($script:RemoveFail){throw 'q'}; $script:Rules[$PolicyStore].Remove($Name); if(-not $script:ResidueAfterRemove){$script:Rules['ActiveStore'].Remove($Name)} }
function Start-Sleep { param($Milliseconds) }
$required = @('Get-NetUDPEndpoint','Get-NetFirewallProfile','Get-NetFirewallRule','Get-NetFirewallPortFilter','Get-NetFirewallApplicationFilter','Get-NetFirewallServiceFilter','Get-NetFirewallAddressFilter','Get-NetFirewallInterfaceFilter','Get-NetFirewallInterfaceTypeFilter','New-NetFirewallRule','Remove-NetFirewallRule','Start-Sleep')
foreach ($name in $required) { if ($null -eq (Get-Command -Name $name -CommandType Function -ErrorAction SilentlyContinue)) { Write-Output "MISSING_STUB=$name"; exit 3 } }
"""


def run_script(script):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=60,
    )


def parse_fields(stdout):
    result = {}
    for line in stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def main_script(scenario_setup="", *, timeout=False, token=TOKEN, stubs=STUBS):
    main, _ = load_blocks()
    main = main.replace("<OWNER_TOKEN>", token)
    if timeout:
        main = main.replace("AddSeconds(60)", "AddSeconds(-1)")
        main = main.replace(
            "    Assert-PPDeadline\n    try {\n        $createStarted = $true",
            "    try {\n        $createStarted = $true",
        )
    script = stubs.replace("TOKEN_VALUE", TOKEN)
    script += "\n" + scenario_setup + "\n"
    script += "\n$ErrorActionPreference = 'Stop'\n" + main
    return script


def recovery_script(scenario_setup="", *, token=TOKEN, stubs=STUBS):
    _, recovery = load_blocks()
    recovery = recovery.replace("<OWNER_TOKEN>", token)
    addresses = ",".join("'" + value + "'" for value in address_list())
    script = stubs.replace("TOKEN_VALUE", TOKEN)
    script += "\n$script:SeedRemote = @(" + addresses + ")\n"
    script += "\n" + scenario_setup + "\n"
    script += "\n$ErrorActionPreference = 'Stop'\n" + recovery
    return script


def seed_exact_rule(store="PersistentStore", *, description=DESCRIPTION, protocol="UDP"):
    return (
        f"$script:Rules['{store}'][$script:RuleName] = New-FakeRule "
        f"-Name $script:RuleName -DisplayName $script:DisplayName "
        f"-Description '{description}' -Protocol '{protocol}' "
        f"-LocalPort '37016' -RemoteAddress $script:SeedRemote"
    )


class FirewallTempBlockPowerShellTests(unittest.TestCase):
    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_normal_with_stubs(self):
        result = run_script(main_script())
        self.assertEqual(result.returncode, 0, result.stderr)
        fields = parse_fields(result.stdout)
        self.assertEqual(fields["PLAN_RESULT"], "ok")
        self.assertEqual(fields["CLEANUP_STATUS"], "ok")
        self.assertEqual(fields["RESIDUE"], "false")
        self.assertEqual(fields["CREATE_STARTED"], "True")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_counterexamples_with_stubs(self):
        cases = (
            (
                "port",
                "$script:Udp = @([pscustomobject]@{LocalPort=37016})",
                "port_in_use",
                "nothing_to_remove",
            ),
            (
                "name",
                "$script:Rules['PersistentStore'][$script:RuleName] = "
                "New-FakeRule -Name $script:RuleName -DisplayName 'other' "
                "-Description 'other'",
                "name_conflict",
                "not_created",
            ),
            (
                "residue",
                "$script:Rules['ActiveStore']['old'] = New-FakeRule "
                "-Name 'old' -DisplayName 'Project Pilot temporary 37016 "
                "inbound block old' -Description 'old'",
                "residue_found",
                "nothing_to_remove",
            ),
            (
                "query",
                "$script:RuleQueryFail = $true",
                "rule_query_failed",
                "cleanup_query_failed",
            ),
        )
        for name, setup, reason, cleanup in cases:
            with self.subTest(name=name):
                result = run_script(main_script(setup))
                self.assertEqual(result.returncode, 0, result.stderr)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["PLAN_RESULT"], "aborted")
                self.assertEqual(fields["PLAN_REASON"], reason)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_partial_timeout_and_verify_failures(self):
        cases = (
            ("partial", "$script:CreateFailAfter = $true", False,
             "create_failed", "ok"),
            ("timeout", "", True, "timeout", "ok"),
            ("effective", "$script:CreateBadEffective = $true", False,
             "effective_rule_mismatch", "ok"),
            ("persistent", "$script:CreateBadPersistent = $true", False,
             "rule_mismatch", "persistent_mismatch"),
        )
        for name, setup, timeout, reason, cleanup in cases:
            with self.subTest(name=name):
                result = run_script(
                    main_script(setup, timeout=timeout)
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["PLAN_RESULT"], "aborted")
                self.assertEqual(fields["PLAN_REASON"], reason)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_cleanup_and_query_failures(self):
        cases = (
            ("remove_fail", "$script:RemoveFail = $true",
             "cleanup_failed", "cleanup_failed", "unknown"),
            ("residue", "$script:ResidueAfterRemove = $true",
             "cleanup_failed", "residue", "true"),
            ("query_after", "$script:RuleQueryFailAfterCreate = $true",
             "aborted", "cleanup_query_failed", "unknown"),
        )
        for name, setup, status, cleanup, residue in cases:
            with self.subTest(name=name):
                result = run_script(main_script(setup))
                self.assertEqual(result.returncode, 0, result.stderr)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["PLAN_RESULT"], status)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)
                self.assertEqual(fields["RESIDUE"], residue)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_missing_stub_aborts(self):
        stubs = STUBS.replace(
            "function Get-NetUDPEndpoint { param($LocalPort) if($script:PortFail){throw 'q'}; return @($script:Udp) }",
            "",
        )
        result = run_script(main_script(stubs=stubs))
        self.assertEqual(result.returncode, 3)
        self.assertIn("MISSING_STUB=Get-NetUDPEndpoint", result.stdout)
        self.assertNotIn("PLAN_RESULT=", result.stdout)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_recovery_normal_and_counterexamples(self):
        cases = (
            ("normal", seed_exact_rule(), "no_residue"),
            ("active_only", seed_exact_rule("ActiveStore"),
             "persistent_not_unique"),
            ("mismatch", seed_exact_rule(description="other"),
             "rule_mismatch"),
            ("query", "$script:RuleQueryFail = $true", "query_failed"),
            ("remove_fail", seed_exact_rule() + "\n$script:RemoveFail = $true",
             "remove_failed"),
            ("residue", seed_exact_rule("PersistentStore")
             + "\n" + seed_exact_rule("ActiveStore")
             + "\n$script:ResidueAfterRemove = $true", "residue"),
            ("active_query", seed_exact_rule()
             + "\n$script:ActiveQueryFail = $true", "query_failed"),
        )
        for name, setup, expected in cases:
            with self.subTest(name=name):
                result = run_script(recovery_script(setup))
                self.assertEqual(result.returncode, 0, result.stderr)
                fields = parse_fields(result.stdout)
                self.assertEqual(fields["RECOVERY_RESULT"], expected)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_recovery_invalid_token(self):
        result = run_script(recovery_script(token="bad"))
        fields = parse_fields(result.stdout)
        self.assertEqual(fields["RECOVERY_RESULT"], "invalid_token")


if __name__ == "__main__":
    unittest.main()
