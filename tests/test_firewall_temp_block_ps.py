import ipaddress
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
TOKEN = "0123456789abcdef0123456789abcdef"
RULE_NAME = "ProjectPilot.TempBlock.37016." + TOKEN


def load_blocks():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected token/launch, main and recovery blocks")
    return blocks[0], blocks[1], blocks[2]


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
Import-Module Microsoft.PowerShell.Management -ErrorAction Stop
$ErrorActionPreference = 'Stop'
$script:Token = $env:PP_TEST_TOKEN
$script:RuleName = 'ProjectPilot.TempBlock.37016.' + $script:Token
$script:DisplayName = 'Project Pilot temporary 37016 inbound block ' + $script:Token
$script:Description = 'ProjectPilot.TempBlock.37016; owner=' + $script:Token
$script:Rules = @{ PersistentStore = [ordered]@{}; ActiveStore = [ordered]@{} }
$script:Udp = @()
$script:ProfileFail = $false
$script:ProfileMode = 'True'
$script:RuleQueryFail = $false
$script:RuleQueryFailAfterCreate = $false
$script:PersistentQueryFailAfterCreate = $false
$script:ActiveQueryFail = $false
$script:ActiveQueryFailAfterCreate = $false
$script:PortFail = $false
$script:CreateFailBefore = $false
$script:CreateFailAfter = $false
$script:CreateBadPersistent = $false
$script:CreateBadEffective = $false
$script:ActiveNotConfirmed = $false
$script:ActiveMissing = $false
$script:RemoveFail = $false
$script:ResidueAfterRemove = $false
$script:Created = 0
$script:RemoveCalls = 0
$script:LastRemoved = ''
$script:SeedRemote = @()
function New-FakeRule { param($Name,$DisplayName,$Description,$Protocol='UDP',$LocalPort='37016',$RemoteAddress=$null,$LocalAddress='Any',$Primary='OK',$Enforcement='Full') $remote=@($RemoteAddress); if($null -eq $RemoteAddress){$remote=@($script:SeedRemote)}; return [pscustomobject]@{ Name=$Name; DisplayName=$DisplayName; Description=$Description; Direction='Inbound'; Action='Block'; Enabled='True'; Profile='Any'; PrimaryStatus=$Primary; EnforcementStatus=$Enforcement; Filters=@{ Port=[pscustomobject]@{Protocol=$Protocol;LocalPort=@($LocalPort);RemotePort=@('Any')}; App=[pscustomobject]@{Program='Any'}; Svc=[pscustomobject]@{Service='Any'}; Addr=[pscustomobject]@{LocalAddress=@($LocalAddress);RemoteAddress=$remote}; Iface=[pscustomobject]@{InterfaceAlias=@('Any')}; IfType=[pscustomobject]@{InterfaceType=@('Any')} } } }
function Get-NetUDPEndpoint { param($LocalPort) if($script:PortFail){throw 'q'}; return @($script:Udp) }
enum GpoBoolean { True; False; NotConfigured }
function Get-NetFirewallProfile { param($PolicyStore) if($script:ProfileFail){throw 'q'}; $rows=@(); foreach($name in @('Domain','Private','Public')){ $p=[ordered]@{Name=$name;Enabled='True'}; if($script:ProfileMode -eq 'True'){$p.AllowLocalFirewallRules=$true} elseif($script:ProfileMode -eq 'EnumTrue'){$p.AllowLocalFirewallRules=[GpoBoolean]::True} elseif($script:ProfileMode -eq 'False'){$p.AllowLocalFirewallRules=$false} elseif($script:ProfileMode -eq 'EnumFalse'){$p.AllowLocalFirewallRules=[GpoBoolean]::False} elseif($script:ProfileMode -eq 'NotConfigured'){$p.AllowLocalFirewallRules=[GpoBoolean]::NotConfigured} elseif($script:ProfileMode -eq 'Unknown'){$p.AllowLocalFirewallRules='True'}; $rows += [pscustomobject]$p }; return $rows }
function Get-NetFirewallRule { param($PolicyStore) if($script:RuleQueryFail){throw 'q'}; if($script:RuleQueryFailAfterCreate -and $script:Created -gt 0){throw 'q'}; if($script:PersistentQueryFailAfterCreate -and $script:Created -gt 0 -and $PolicyStore -eq 'PersistentStore'){throw 'q'}; if($script:ActiveQueryFail){throw 'q'}; if($script:ActiveQueryFailAfterCreate -and $script:Created -gt 0 -and $PolicyStore -eq 'ActiveStore'){throw 'q'}; return @($script:Rules[$PolicyStore].Values) }
function Get-NetFirewallPortFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Port }
function Get-NetFirewallApplicationFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.App }
function Get-NetFirewallServiceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Svc }
function Get-NetFirewallAddressFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Addr }
function Get-NetFirewallInterfaceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Iface }
function Get-NetFirewallInterfaceTypeFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.IfType }
function New-NetFirewallRule { param($PolicyStore,$Name,$DisplayName,$Description,$Direction,$Action,$Protocol,$LocalPort,$RemoteAddress,$Profile,$Enabled) if($script:CreateFailBefore){throw 'q'}; $rule=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $RemoteAddress; $script:Rules[$PolicyStore][$Name]=$rule; if(-not $script:ActiveMissing){$primary='OK';$enforcement='Full'; if($script:ActiveNotConfirmed){$primary='Inactive';$enforcement='None'}; $script:Rules['ActiveStore'][$Name]=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $RemoteAddress -Primary $primary -Enforcement $enforcement}; $script:Created++; if($script:CreateBadPersistent){$script:Rules[$PolicyStore][$Name].Filters.Addr.RemoteAddress=@($RemoteAddress | Select-Object -First 135)}; if($script:CreateBadEffective){$script:Rules['ActiveStore'][$Name].Filters.Port.Protocol='TCP'}; if($script:CreateFailAfter){throw 'q'}; return $rule }
function Remove-NetFirewallRule { param($PolicyStore,$Name) if($script:RemoveFail){throw 'q'}; $script:RemoveCalls++; $script:LastRemoved=$Name; $script:Rules[$PolicyStore].Remove($Name); if(-not $script:ResidueAfterRemove){$script:Rules['ActiveStore'].Remove($Name)} }
function Start-Sleep { param($Milliseconds) }
$required = @('Get-NetUDPEndpoint','Get-NetFirewallProfile','Get-NetFirewallRule','Get-NetFirewallPortFilter','Get-NetFirewallApplicationFilter','Get-NetFirewallServiceFilter','Get-NetFirewallAddressFilter','Get-NetFirewallInterfaceFilter','Get-NetFirewallInterfaceTypeFilter','New-NetFirewallRule','Remove-NetFirewallRule','Start-Sleep')
foreach ($name in $required) { if ($null -eq (Get-Command -Name $name -CommandType Function -ErrorAction SilentlyContinue)) { Write-Output "MISSING_STUB=$name"; exit 3 } }
"""


def run_script(script, env=None):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=60, env=env,
    )


def parse_fields(stdout):
    result = {}
    for line in stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def ps_quote(value):
    return "'" + value.replace("'", "''") + "'"


def make_root():
    return tempfile.mkdtemp(prefix="pp_fw_root_")


def record_path(root, token=TOKEN):
    return Path(root) / (token + ".attempt")


def write_record(root, content, token=TOKEN):
    path = record_path(root, token)
    path.write_text(content, encoding="utf-8")
    return path


def test_env(token=TOKEN, apply_env=False):
    env = os.environ.copy()
    env["PP_TEST_TOKEN"] = token
    if apply_env:
        env["PP_RECOVERY_APPLY"] = "1"
    else:
        env.pop("PP_RECOVERY_APPLY", None)
    return env


def main_script(root, setup="", *, timeout=False, stubs=STUBS):
    _, main, _ = load_blocks()
    main = main.replace(
        "'C:\\ProgramData\\ProjectPilot\\TempBlockAttempts'",
        ps_quote(root),
    )
    if timeout:
        main = main.replace("AddSeconds(60)", "AddSeconds(-1)")
        main = main.replace(
            "    Assert-PPDeadline\n    try {\n        $cursor",
            "    try {\n        $cursor",
        )
    script = stubs + "\n" + setup + "\n"
    script += "\n& {\n" + main + "\n} -AttemptId " + ps_quote(TOKEN) + "\n"
    script += (
        'Write-Output "REMOVE_COUNT=$($script:RemoveCalls)"\n'
        'Write-Output "REMOVE_TARGET=$($script:LastRemoved)"\n'
    )
    return script


def recovery_script(root, setup="", *, apply=False, stubs=STUBS):
    _, _, recovery = load_blocks()
    recovery = recovery.replace(
        "'C:\\ProgramData\\ProjectPilot\\TempBlockAttempts'",
        ps_quote(root),
    )
    addresses = ",".join(ps_quote(value) for value in address_list())
    script = stubs + "\n$script:SeedRemote = @(" + addresses + ")\n"
    script += setup + "\n"
    invoke = "& {\n" + recovery + "\n} -AttemptId " + ps_quote(TOKEN)
    if apply:
        invoke += " -Apply"
    script += invoke + "\n"
    script += (
        'Write-Output "REMOVE_COUNT=$($script:RemoveCalls)"\n'
        'Write-Output "REMOVE_TARGET=$($script:LastRemoved)"\n'
    )
    return script


def seed_exact_rule(store="PersistentStore", *, description=None, protocol="UDP"):
    description = description or (
        "ProjectPilot.TempBlock.37016; owner=" + TOKEN
    )
    return (
        f"$script:Rules['{store}'][$script:RuleName] = New-FakeRule "
        f"-Name $script:RuleName -DisplayName $script:DisplayName "
        f"-Description '{description}' -Protocol '{protocol}' "
        f"-LocalPort '37016' -RemoteAddress $script:SeedRemote"
    )


class FirewallTempBlockPowerShellTests(unittest.TestCase):
    def new_root(self):
        root = make_root()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        return root

    def run_main(self, setup="", *, timeout=False, root=None, pre_record=None):
        root = root or self.new_root()
        if pre_record is not None:
            write_record(root, pre_record)
        result = run_script(
            main_script(root, setup, timeout=timeout), env=test_env()
        )
        return result, parse_fields(result.stdout), root

    def run_recovery(self, setup="", *, apply=False, root=None, record=None,
                     apply_env=False):
        root = root or self.new_root()
        if record is not None:
            write_record(root, record)
        result = run_script(
            recovery_script(root, setup, apply=apply),
            env=test_env(apply_env=apply_env),
        )
        return result, parse_fields(result.stdout), root

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_normal_with_stubs(self):
        result, fields, root = self.run_main()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["PLAN_RESULT"], "ok")
        self.assertEqual(fields["CLEANUP_STATUS"], "ok")
        self.assertEqual(fields["RESIDUE"], "false")
        self.assertEqual(fields["CREATE_STARTED"].lower(), "true")
        self.assertEqual(fields["REMOVE_COUNT"], "1")
        self.assertEqual(fields["REMOVE_TARGET"], RULE_NAME)
        text = record_path(root).read_text(encoding="utf-8")
        self.assertEqual(
            text,
            f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={TOKEN}|STATE=ATTEMPTED",
        )

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_counterexamples_with_stubs(self):
        cases = (
            ("port", "$script:Udp = @([pscustomobject]@{LocalPort=37016})",
             "port_in_use", "nothing_to_remove"),
            ("name", "$script:Rules['PersistentStore'][$script:RuleName] = "
             "New-FakeRule -Name $script:RuleName -DisplayName 'other' "
             "-Description 'other'", "name_conflict", "not_created"),
            ("residue", "$script:Rules['ActiveStore']['old'] = New-FakeRule "
             "-Name 'old' -DisplayName 'Project Pilot temporary 37016 "
             "inbound block old' -Description 'old'",
             "residue_found", "nothing_to_remove"),
            ("query", "$script:RuleQueryFail = $true",
             "rule_query_failed", "cleanup_query_failed"),
        )
        for name, setup, reason, cleanup in cases:
            with self.subTest(name=name):
                result, fields, root = self.run_main(setup)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["PLAN_RESULT"], "aborted")
                self.assertEqual(fields["PLAN_REASON"], reason)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)
                self.assertEqual(fields["REMOVE_COUNT"], "0")
                self.assertFalse(record_path(root).exists())

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_profile_modes(self):
        cases = (
            ("bool_true", "True", "ok"),
            ("enum_true", "EnumTrue", "ok"),
            ("bool_false", "False", "aborted"),
            ("enum_false", "EnumFalse", "aborted"),
            ("missing", "Missing", "aborted"),
            ("enum_not_configured", "NotConfigured", "aborted"),
            ("unknown_type", "Unknown", "aborted"),
        )
        for name, mode, status in cases:
            with self.subTest(name=name):
                result, fields, root = self.run_main(
                    f"$script:ProfileMode = '{mode}'"
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["PLAN_RESULT"], status)
                if status == "aborted":
                    self.assertEqual(fields["PLAN_REASON"], "policy_unavailable")
                    self.assertEqual(fields["REMOVE_COUNT"], "0")
                    self.assertFalse(record_path(root).exists())

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_record_create_new_and_root_checks(self):
        root = self.new_root()
        path = write_record(root, "sentinel")
        result, fields, _ = self.run_main(root=root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["PLAN_RESULT"], "aborted")
        self.assertEqual(fields["PLAN_REASON"], "attempt_record_failed")
        self.assertEqual(fields["CREATE_STARTED"].lower(), "false")
        self.assertEqual(fields["REMOVE_COUNT"], "0")
        self.assertEqual(path.read_text(encoding="utf-8"), "sentinel")

        missing = os.path.join(tempfile.gettempdir(), "pp_missing_root_xyz")
        if os.path.exists(missing):
            shutil.rmtree(missing, ignore_errors=True)
        result, fields, _ = self.run_main(root=missing)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["PLAN_RESULT"], "aborted")
        self.assertEqual(fields["PLAN_REASON"], "attempt_record_failed")
        self.assertEqual(fields["REMOVE_COUNT"], "0")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_invalid_attempt_id(self):
        _, main, _ = load_blocks()
        root = self.new_root()
        main = main.replace(
            "'C:\\ProgramData\\ProjectPilot\\TempBlockAttempts'",
            ps_quote(root),
        )
        script = STUBS + "\n$script:Token='bad'\n& {\n" + main + "\n} -AttemptId 'bad'\n"
        result = run_script(script, env=test_env(token="bad"))
        fields = parse_fields(result.stdout)
        self.assertEqual(fields["PLAN_RESULT"], "aborted")
        self.assertEqual(fields["PLAN_REASON"], "invalid_attempt_id")
        self.assertEqual(fields["CREATE_STARTED"].lower(), "false")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_partial_timeout_and_verify_failures(self):
        cases = (
            ("partial", "$script:CreateFailAfter = $true", False,
             "create_failed", "ok", "1"),
            ("timeout", "", True, "timeout", "ok", "1"),
            ("effective", "$script:CreateBadEffective = $true", False,
             "effective_rule_mismatch", "ok", "1"),
            ("persistent", "$script:CreateBadPersistent = $true", False,
             "rule_mismatch", "persistent_mismatch", "0"),
            ("not_confirmed", "$script:ActiveNotConfirmed = $true", False,
             "effective_not_confirmed", "ok", "1"),
        )
        for name, setup, timeout, reason, cleanup, removals in cases:
            with self.subTest(name=name):
                result, fields, _ = self.run_main(setup, timeout=timeout)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["PLAN_RESULT"], "aborted")
                self.assertEqual(fields["PLAN_REASON"], reason)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)
                self.assertEqual(fields["REMOVE_COUNT"], removals)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_cleanup_and_query_failures(self):
        cases = (
            ("remove_fail", "$script:RemoveFail = $true",
             "cleanup_failed", "cleanup_failed", "unknown", "0"),
            ("residue", "$script:ResidueAfterRemove = $true",
             "cleanup_failed", "residue", "true", "1"),
            ("query_after", "$script:RuleQueryFailAfterCreate = $true",
             "aborted", "cleanup_query_failed", "unknown", "0"),
            ("persistent_read", "$script:PersistentQueryFailAfterCreate = $true",
             "aborted", "cleanup_query_failed", "unknown", "0"),
        )
        for name, setup, status, cleanup, residue, removals in cases:
            with self.subTest(name=name):
                result, fields, _ = self.run_main(setup)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["PLAN_RESULT"], status)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)
                self.assertEqual(fields["RESIDUE"], residue)
                self.assertEqual(fields["REMOVE_COUNT"], removals)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_active_query_failure_keeps_persistent_cleanup(self):
        result, fields, _ = self.run_main(
            "$script:ActiveQueryFailAfterCreate = $true"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["PLAN_RESULT"], "aborted")
        self.assertEqual(fields["PLAN_REASON"], "rule_query_failed")
        self.assertEqual(fields["CLEANUP_STATUS"], "residue_query_failed")
        self.assertEqual(fields["RESIDUE"], "unknown")
        self.assertEqual(fields["REMOVE_COUNT"], "1")
        self.assertEqual(fields["REMOVE_TARGET"], RULE_NAME)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_missing_stub_aborts(self):
        stubs = STUBS.replace(
            "function Get-NetUDPEndpoint { param($LocalPort) "
            "if($script:PortFail){throw 'q'}; return @($script:Udp) }",
            "",
        )
        root = self.new_root()
        result = run_script(main_script(root, stubs=stubs), env=test_env())
        self.assertEqual(result.returncode, 3)
        self.assertIn("MISSING_STUB=Get-NetUDPEndpoint", result.stdout)
        self.assertNotIn("PLAN_RESULT=", result.stdout)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_recovery_default_read_only_and_record_checks(self):
        valid = f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={TOKEN}|STATE=ATTEMPTED"
        cases = (
            ("read_only", seed_exact_rule(), valid, False, False,
             "read_only_verified", "0"),
            ("env_apply_ignored", seed_exact_rule(), valid, False, True,
             "read_only_verified", "0"),
            ("ready", seed_exact_rule(),
             f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={TOKEN}|STATE=READY", True, False,
             "record_invalid", "0"),
            ("missing", seed_exact_rule(), None, True, False,
             "record_invalid", "0"),
            ("wrong_id", seed_exact_rule(),
             f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={'f' * 32}|STATE=ATTEMPTED",
             True, False, "record_invalid", "0"),
            ("forged", seed_exact_rule(), "forged", True, False,
             "record_invalid", "0"),
        )
        for name, setup, record, apply, apply_env, expected, removals in cases:
            with self.subTest(name=name):
                result, fields, _ = self.run_recovery(
                    setup, apply=apply, record=record, apply_env=apply_env
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["RECOVERY_RESULT"], expected)
                self.assertEqual(fields["REMOVE_COUNT"], removals)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_recovery_apply_branches(self):
        valid = f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={TOKEN}|STATE=ATTEMPTED"
        cases = (
            ("normal", seed_exact_rule(), "no_residue", "1"),
            ("active_only", seed_exact_rule("ActiveStore"),
             "persistent_not_unique", "0"),
            ("mismatch", seed_exact_rule(description="other"),
             "rule_mismatch", "0"),
            ("query", "$script:RuleQueryFail = $true", "query_failed", "0"),
            ("remove_fail", seed_exact_rule() + "\n$script:RemoveFail = $true",
             "remove_failed", "0"),
            ("residue", seed_exact_rule("PersistentStore")
             + "\n" + seed_exact_rule("ActiveStore")
             + "\n$script:ResidueAfterRemove = $true", "residue", "1"),
            ("active_query", seed_exact_rule()
             + "\n$script:ActiveQueryFail = $true", "query_failed", "0"),
        )
        for name, setup, expected, removals in cases:
            with self.subTest(name=name):
                result, fields, _ = self.run_recovery(
                    setup, apply=True, record=valid
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["RECOVERY_RESULT"], expected)
                self.assertEqual(fields["REMOVE_COUNT"], removals)
                if removals == "1":
                    self.assertEqual(fields["REMOVE_TARGET"], RULE_NAME)


if __name__ == "__main__":
    unittest.main()
