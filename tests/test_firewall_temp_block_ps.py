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
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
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
$script:ActiveNotApplicable = $false
$script:ActiveUnknown = $false
$script:ActiveEmpty = $false
$script:ActivePrimaryNull = $false
$script:MaskAddresses = $false
$script:ActiveMissing = $false
$script:RemoveFail = $false
$script:ResidueAfterRemove = $false
$script:Created = 0
$script:RemoveAttempts = 0
$script:LastRemoveAttempt = ''
$script:RemoveCalls = 0
$script:LastRemoved = ''
$script:SeedRemote = @()
enum GpoBoolean { True; False; NotConfigured }
function New-FakeRule { param($Name,$DisplayName,$Description,$Protocol='UDP',$LocalPort='37016',$RemoteAddress=$null,$LocalAddress='Any',$Primary='OK',$Enforcement='Full') $remote=@($RemoteAddress); if($null -eq $RemoteAddress){$remote=@($script:SeedRemote)}; return [pscustomobject]@{ Name=$Name; DisplayName=$DisplayName; Description=$Description; Direction='Inbound'; Action='Block'; Enabled='True'; Profile='Any'; PrimaryStatus=$Primary; EnforcementStatus=$Enforcement; Filters=@{ Port=[pscustomobject]@{Protocol=$Protocol;LocalPort=@($LocalPort);RemotePort=@('Any')}; App=[pscustomobject]@{Program='Any'}; Svc=[pscustomobject]@{Service='Any'}; Addr=[pscustomobject]@{LocalAddress=@($LocalAddress);RemoteAddress=$remote}; Iface=[pscustomobject]@{InterfaceAlias=@('Any')}; IfType=[pscustomobject]@{InterfaceType=@('Any')} } } }
function Get-NetUDPEndpoint { param($LocalPort) if($script:PortFail){throw 'q'}; return @($script:Udp) }
function Get-NetFirewallProfile { param($PolicyStore) if($script:ProfileFail){throw 'q'}; $rows=@(); foreach($name in @('Domain','Private','Public')){ $p=[ordered]@{Name=$name;Enabled='True'}; if($script:ProfileMode -eq 'True'){$p.AllowLocalFirewallRules=$true} elseif($script:ProfileMode -eq 'EnumTrue'){$p.AllowLocalFirewallRules=[GpoBoolean]::True} elseif($script:ProfileMode -eq 'False'){$p.AllowLocalFirewallRules=$false} elseif($script:ProfileMode -eq 'EnumFalse'){$p.AllowLocalFirewallRules=[GpoBoolean]::False} elseif($script:ProfileMode -eq 'NotConfigured'){$p.AllowLocalFirewallRules=[GpoBoolean]::NotConfigured} elseif($script:ProfileMode -eq 'Unknown'){$p.AllowLocalFirewallRules='True'}; $rows += [pscustomobject]$p }; return $rows }
function Get-NetFirewallRule { param($PolicyStore) if($script:RuleQueryFail){throw 'q'}; if($script:RuleQueryFailAfterCreate -and $script:Created -gt 0){throw 'q'}; if($script:PersistentQueryFailAfterCreate -and $script:Created -gt 0 -and $PolicyStore -eq 'PersistentStore'){throw 'q'}; if($script:ActiveQueryFail){throw 'q'}; if($script:ActiveQueryFailAfterCreate -and $script:Created -gt 0 -and $PolicyStore -eq 'ActiveStore'){throw 'q'}; return @($script:Rules[$PolicyStore].Values) }
function Get-NetFirewallPortFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Port }
function Get-NetFirewallApplicationFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.App }
function Get-NetFirewallServiceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Svc }
function Get-NetFirewallAddressFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Addr }
function Get-NetFirewallInterfaceFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.Iface }
function Get-NetFirewallInterfaceTypeFilter { param($AssociatedNetFirewallRule) return $AssociatedNetFirewallRule.Filters.IfType }
function ConvertTo-PPTestMaskForm { param($Values) $map=@{'0.0.0.0/2'='0.0.0.0/192.0.0.0';'64.0.0.0/3'='64.0.0.0/224.0.0.0';'96.0.0.0/4'='96.0.0.0/240.0.0.0';'112.0.0.0/5'='112.0.0.0/248.0.0.0';'120.0.0.0/6'='120.0.0.0/252.0.0.0';'124.0.0.0/7'='124.0.0.0/254.0.0.0';'126.0.0.0/8'='126.0.0.0/255.0.0.0';'128.0.0.0/1'='128.0.0.0/128.0.0.0'}; return @($Values | ForEach-Object { $k=[string]$_; if($map.ContainsKey($k)){ $map[$k] } else { $k } }) }
function New-NetFirewallRule { param($PolicyStore,$Name,$DisplayName,$Description,$Direction,$Action,$Protocol,$LocalPort,$RemoteAddress,$Profile,$Enabled) if($script:CreateFailBefore){throw 'q'}; $storedRemote=$RemoteAddress; if($script:MaskAddresses){$storedRemote=ConvertTo-PPTestMaskForm $RemoteAddress}; $rule=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $storedRemote; $script:Rules[$PolicyStore][$Name]=$rule; if(-not $script:ActiveMissing){$primary='OK';$enforcement='Full'; if($script:ActiveNotConfirmed){$primary='Inactive';$enforcement='None'} elseif($script:ActiveNotApplicable){$enforcement='NotApplicable'} elseif($script:ActiveUnknown){$enforcement='Unknown'} elseif($script:ActiveEmpty){$primary='';$enforcement=''} elseif($script:ActivePrimaryNull){$primary=$null}; $script:Rules['ActiveStore'][$Name]=New-FakeRule -Name $Name -DisplayName $DisplayName -Description $Description -Protocol $Protocol -LocalPort $LocalPort -RemoteAddress $storedRemote -Primary $primary -Enforcement $enforcement}; $script:Created++; if($script:CreateBadPersistent){$script:Rules[$PolicyStore][$Name].Filters.Addr.RemoteAddress=@($storedRemote | Select-Object -First 135)}; if($script:CreateBadEffective){$script:Rules['ActiveStore'][$Name].Filters.Port.Protocol='TCP'}; if($script:CreateFailAfter){throw 'q'}; return $rule }
function Remove-NetFirewallRule { param($PolicyStore,$Name) $script:RemoveAttempts++; $script:LastRemoveAttempt=$Name; if($script:RemoveFail){throw 'q'}; $script:RemoveCalls++; $script:LastRemoved=$Name; $script:Rules[$PolicyStore].Remove($Name); if(-not $script:ResidueAfterRemove){$script:Rules['ActiveStore'].Remove($Name)}; Write-Output ('PP_TEST_REMOVE=' + $PolicyStore + '|' + $Name + '|' + $script:Rules['PersistentStore'].Count + '|' + $script:Rules['ActiveStore'].Count) }
function Start-Sleep { param($Milliseconds) }
$required = @('Get-NetUDPEndpoint','Get-NetFirewallProfile','Get-NetFirewallRule','Get-NetFirewallPortFilter','Get-NetFirewallApplicationFilter','Get-NetFirewallServiceFilter','Get-NetFirewallAddressFilter','Get-NetFirewallInterfaceFilter','Get-NetFirewallInterfaceTypeFilter','New-NetFirewallRule','Remove-NetFirewallRule','Start-Sleep')
foreach ($name in $required) { if ($null -eq (Get-Command -Name $name -CommandType Function -ErrorAction SilentlyContinue)) { Write-Output "MISSING_STUB=$name"; exit 3 } }
"""


def run_script(script, env=None, timeout=60):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=timeout, env=env,
        creationflags=CREATE_NO_WINDOW,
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


def child_script(root, setup="", *, timeout=False, token=TOKEN, stubs=STUBS):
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
    return (
        stubs + "\n$script:Token = " + ps_quote(token) + "\n"
        + "$script:RuleName = 'ProjectPilot.TempBlock.37016.' + $script:Token\n"
        + "$script:DisplayName = 'Project Pilot temporary 37016 inbound block ' + $script:Token\n"
        + "$script:Description = 'ProjectPilot.TempBlock.37016; owner=' + $script:Token\n"
        + setup + "\n& {\n" + main + "\n} -AttemptId " + ps_quote(token) + "\n"
    )


def run_parent(child):
    with tempfile.TemporaryDirectory(prefix="pp_child_") as folder:
        child_path = Path(folder) / "child.ps1"
        child_path.write_text(child, encoding="utf-8")
        child_out = Path(folder) / "child.out"
        script = r"""
$PSModuleAutoLoadingPreference = 'None'
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
Import-Module Microsoft.PowerShell.Management -ErrorAction Stop
function Get-PPOutcomeCode { param([int]$ExitCode) if ($ExitCode -in @(20, 21, 22)) { return $ExitCode }; return 22 }
$child = [IO.File]::ReadAllText("CHILD_PATH")
$childOut = "CHILD_OUT_PATH"
$exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$p = Start-Process -FilePath $exe -ArgumentList @('-NoProfile','-NonInteractive','-Command',$child) -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $childOut
if (Test-Path -LiteralPath $childOut) { Get-Content -LiteralPath $childOut -Encoding UTF8 | ForEach-Object { Write-Output $_ } }
$out = Get-PPOutcomeCode $p.ExitCode
Write-Output "CHILD_EXIT=$($p.ExitCode)"
Write-Output "OUTCOME=$out"
Write-Output "CMDLEN=$($child.Length)"
""".replace("CHILD_PATH", str(child_path).replace("\\", "\\\\")).replace("CHILD_OUT_PATH", str(child_out).replace("\\", "\\\\"))
        return run_script(script, env=test_env())


def recovery_script(root, setup="", *, apply=False, stubs=STUBS):
    _, _, recovery = load_blocks()
    recovery = recovery.replace(
        "'C:\\ProgramData\\ProjectPilot\\TempBlockAttempts'",
        ps_quote(root),
    )
    addresses = ",".join(ps_quote(value) for value in address_list())
    script = stubs + "\n$script:SeedRemote = @(" + addresses + ")\n"
    script += "$script:Token = " + ps_quote(TOKEN) + "\n"
    script += "$script:RuleName = 'ProjectPilot.TempBlock.37016.' + $script:Token\n"
    script += "$script:DisplayName = 'Project Pilot temporary 37016 inbound block ' + $script:Token\n"
    script += "$script:Description = 'ProjectPilot.TempBlock.37016; owner=' + $script:Token\n"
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

    def run_main(self, setup="", *, timeout=False, root=None, token=TOKEN):
        root = root or self.new_root()
        result = run_parent(
            child_script(root, setup, timeout=timeout, token=token)
        )
        fields = parse_fields(result.stdout)
        return result, fields, root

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
    def test_main_normal_and_no_extra_files(self):
        result, fields, root = self.run_main()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["CHILD_EXIT"], "20")
        self.assertEqual(fields["OUTCOME"], "20")
        self.assertEqual(
            sorted(p.name for p in Path(root).iterdir()),
            [TOKEN + ".attempt"],
        )
        self.assertEqual(
            record_path(root).read_text(encoding="utf-8"),
            f"PP_TEMP_BLOCK_ATTEMPT_V1|ID={TOKEN}|STATE=ATTEMPTED",
        )

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_aborts_and_cleanup_failure_codes(self):
        cases = (
            ("port", "$script:Udp = @([pscustomobject]@{LocalPort=37016})", "21"),
            ("name", "$script:Rules['PersistentStore'][$script:RuleName] = "
             "New-FakeRule -Name $script:RuleName -DisplayName 'other' "
             "-Description 'other'", "22"),
            ("residue", "$script:Rules['ActiveStore']['old'] = New-FakeRule "
             "-Name 'old' -DisplayName 'Project Pilot temporary 37016 "
             "inbound block old' -Description 'old'", "21"),
            ("query", "$script:RuleQueryFail = $true", "22"),
            ("partial", "$script:CreateFailAfter = $true", "21"),
            ("effective", "$script:CreateBadEffective = $true", "21"),
            ("persistent", "$script:CreateBadPersistent = $true", "22"),
            ("not_confirmed", "$script:ActiveNotConfirmed = $true", "21"),
            ("remove_fail", "$script:RemoveFail = $true", "22"),
            ("residue_after", "$script:ResidueAfterRemove = $true", "22"),
            ("query_after", "$script:RuleQueryFailAfterCreate = $true", "22"),
            ("persistent_read", "$script:PersistentQueryFailAfterCreate = $true", "22"),
            ("active_read", "$script:ActiveQueryFailAfterCreate = $true", "22"),
        )
        for name, setup, expected in cases:
            with self.subTest(name=name):
                result, fields, root = self.run_main(setup)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["CHILD_EXIT"], expected)
                self.assertEqual(fields["OUTCOME"], expected)
                names = [p.name for p in Path(root).iterdir()]
                self.assertFalse(any(n.endswith(".result") for n in names))

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_mask_form_and_not_applicable_paths(self):
        removed_ok = f"PersistentStore|{RULE_NAME}|0|0"
        cases = (
            ("full_positive", "$script:MaskAddresses = $true", "20",
             "ok", "none", "ok", "false", removed_ok),
            (
                "not_applicable_cleanup_ok",
                "$script:MaskAddresses = $true; $script:ActiveNotApplicable = $true",
                "21", "aborted", "effective_not_confirmed", "ok", "false",
                removed_ok,
            ),
            (
                "not_applicable_remove_fail",
                "$script:MaskAddresses = $true; $script:ActiveNotApplicable = $true; $script:RemoveFail = $true",
                "22", "aborted", "effective_not_confirmed",
                "cleanup_failed", "unknown", None,
            ),
            (
                "not_applicable_residue",
                "$script:MaskAddresses = $true; $script:ActiveNotApplicable = $true; $script:ResidueAfterRemove = $true",
                "22", "aborted", "effective_not_confirmed", "residue",
                "true", f"PersistentStore|{RULE_NAME}|0|1",
            ),
            (
                "active_unknown_cleanup_ok",
                "$script:MaskAddresses = $true; $script:ActiveUnknown = $true",
                "21", "aborted", "effective_not_confirmed", "ok", "false",
                removed_ok,
            ),
            (
                "active_empty_cleanup_ok",
                "$script:MaskAddresses = $true; $script:ActiveEmpty = $true",
                "21", "aborted", "effective_not_confirmed", "ok", "false",
                removed_ok,
            ),
            (
                "active_primary_null_cleanup_ok",
                "$script:MaskAddresses = $true; $script:ActivePrimaryNull = $true",
                "21", "aborted", "effective_not_confirmed", "ok", "false",
                removed_ok,
            ),
        )
        for (name, setup, expected, plan, reason, cleanup, residue,
             remove_field) in cases:
            with self.subTest(name=name):
                result, fields, root = self.run_main(setup)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["CHILD_EXIT"], expected)
                self.assertEqual(fields["OUTCOME"], expected)
                self.assertEqual(fields["CREATE_STARTED"], "True")
                self.assertEqual(fields["PLAN_RESULT"], plan)
                self.assertEqual(fields["PLAN_REASON"], reason)
                self.assertEqual(fields["CLEANUP_STATUS"], cleanup)
                self.assertEqual(fields["RESIDUE"], residue)
                if remove_field is None:
                    self.assertNotIn("PP_TEST_REMOVE", fields)
                else:
                    self.assertEqual(fields["PP_TEST_REMOVE"], remove_field)
                self.assertEqual(
                    sorted(p.name for p in Path(root).iterdir()),
                    [TOKEN + ".attempt"],
                )

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_timeout_exit_code(self):
        result, fields, _ = self.run_main(timeout=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["CHILD_EXIT"], "21")
        self.assertEqual(fields["OUTCOME"], "21")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_profile_modes_and_exit_codes(self):
        cases = (
            ("bool_true", "True", "20"),
            ("enum_true", "EnumTrue", "20"),
            ("bool_false", "False", "21"),
            ("enum_false", "EnumFalse", "21"),
            ("missing", "Missing", "21"),
            ("enum_not_configured", "NotConfigured", "21"),
            ("unknown_type", "Unknown", "21"),
        )
        for name, mode, expected in cases:
            with self.subTest(name=name):
                result, fields, _ = self.run_main(
                    f"$script:ProfileMode = '{mode}'"
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(fields["CHILD_EXIT"], expected)
                self.assertEqual(fields["OUTCOME"], expected)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_record_create_and_roots(self):
        root = self.new_root()
        path = write_record(root, "sentinel")
        result, fields, _ = self.run_main(root=root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["CHILD_EXIT"], "21")
        self.assertEqual(path.read_text(encoding="utf-8"), "sentinel")

        missing = os.path.join(tempfile.gettempdir(), "pp_missing_root_xyz")
        if os.path.exists(missing):
            shutil.rmtree(missing, ignore_errors=True)
        result, fields, _ = self.run_main(root=missing)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["CHILD_EXIT"], "21")
        self.assertEqual(fields["OUTCOME"], "21")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_invalid_attempt_id(self):
        result, fields, _ = self.run_main(token="bad")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fields["CHILD_EXIT"], "21")
        self.assertEqual(fields["OUTCOME"], "21")

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_main_missing_stub_aborts(self):
        stubs = STUBS.replace(
            "function Get-NetUDPEndpoint { param($LocalPort) "
            "if($script:PortFail){throw 'q'}; return @($script:Udp) }",
            "",
        )
        root = self.new_root()
        result = run_script(child_script(root, stubs=stubs))
        self.assertEqual(result.returncode, 3)
        self.assertIn("MISSING_STUB=Get-NetUDPEndpoint", result.stdout)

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
