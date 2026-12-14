import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_query_draft.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


def load_code():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 1:
        raise AssertionError("expected exactly one powershell block")
    return blocks[0]


def load_pure(code):
    start = code.index("# BEGIN PURE CLASSIFIERS")
    end = code.index("# END PURE CLASSIFIERS")
    return code[start:end]


def run_powershell(script):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=60,
    )


def parse_last_json(stdout):
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("[") or line.startswith("{"):
            return json.loads(line)
    raise AssertionError("no JSON output: " + stdout[-500:])


class FirewallQueryDraftTests(unittest.TestCase):
    def test_document_is_draft_only(self):
        self.assertEqual(DOC.suffix, ".md")
        self.assertFalse(list((ROOT / "docs").glob("*.ps1")))
        code = load_code()
        lower = code.lower()
        forbidden = (
            "start-process", "runas", "set-content", "out-file", "add-type",
            "invoke-expression", "invoke-webrequest", "invoke-restmethod",
            "downloadstring", "frombase64string", "encodedcommand",
            "register-scheduledtask", "schtasks", "reg add", "get-content",
            "get-childitem", "test-path", "resolve-path", "set-netfirewall",
            "new-netfirewall", "remove-netfirewall", "enable-netfirewall",
            "disable-netfirewall", "rename-netfirewall", "$env:",
        )
        for marker in forbidden:
            self.assertNotIn(marker, lower)
        self.assertNotIn("https://", lower)
        self.assertNotIn("http://", lower)
        allowed = {
            "Get-NetFirewallProfile", "Get-NetConnectionProfile",
            "Get-NetFirewallRule", "Get-NetFirewallApplicationFilter",
            "Get-NetFirewallServiceFilter", "Get-NetFirewallPortFilter",
            "Get-NetFirewallAddressFilter", "Get-NetFirewallInterfaceFilter",
            "Get-NetFirewallInterfaceTypeFilter",
        }
        self.assertEqual(set(re.findall(r"\bGet-Net[A-Za-z]+\b", code)), allowed)

    def test_command_line_has_room(self):
        code = load_code()
        encoded = base64.b64encode(
            code.encode("utf-16-le")
        ).decode("ascii")
        full = "-NoProfile -EncodedCommand " + encoded
        self.assertLess(len(code), 12_000)
        self.assertLess(len(full), 28_000)
        self.assertGreaterEqual(32767 - len(full), 4_000)
        self.assertLess(len("-NoProfile -Command " + code), 20_000)

    @unittest.skipUnless(POWERSHELL, "PowerShell parser unavailable")
    def test_syntax_without_executing_query(self):
        code = load_code()
        script = (
            "$t=$null;$e=$null;"
            "[System.Management.Automation.Language.Parser]::ParseInput("
            "$env:PP_FW_CODE,[ref]$t,[ref]$e)|Out-Null;"
            "if($e.Count -gt 0){"
            "$e|ForEach-Object{$_.Message};exit 1};"
            "'SYNTAX_OK'"
        )
        env = os.environ.copy()
        env["PP_FW_CODE"] = code
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=60, env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SYNTAX_OK", result.stdout)

    @unittest.skipUnless(POWERSHELL, "PowerShell runtime unavailable")
    def test_pure_classifiers_with_synthetic_objects(self):
        code = load_code()
        pure = load_pure(code)
        harness = r"""
$cases = @(
    [pscustomobject]@{ Name='missing'; Program=$null; Service=$null; Protocol=$null; Port=$null; Profile=$null; Active=@(); Remote=$null; Local=$null; Alias=$null; Type=$null; Status='OK'; Expect='Unknown' }
    [pscustomobject]@{ Name='server_definite'; Program='C:\Apps\NorthstarLauncher.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Definite' }
    [pscustomobject]@{ Name='program_any'; Program='Any'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Possible' }
    [pscustomobject]@{ Name='port_multi'; Program='r2ds.exe'; Service='Any'; Protocol='17'; Port='37015,37016'; Profile='Any'; Active=@('Public'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Definite' }
    [pscustomobject]@{ Name='port_range'; Program='Titanfall2.exe'; Service='Any'; Protocol='UDP'; Port='37000-37100'; Profile='Any'; Active=@('Domain'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Definite' }
    [pscustomobject]@{ Name='port_any'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Definite' }
    [pscustomobject]@{ Name='port_other'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37017'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='port_missing'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port=$null; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Unknown' }
    [pscustomobject]@{ Name='protocol_missing'; Program='r2ds.exe'; Service='Any'; Protocol=$null; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Unknown' }
    [pscustomobject]@{ Name='protocol_tcp'; Program='r2ds.exe'; Service='Any'; Protocol='TCP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='active_unknown'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Public'; Active=@(); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Unknown' }
    [pscustomobject]@{ Name='profile_not'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Public'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='profile_list'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Public,Domain'; Active=@('Domain'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Definite' }
    [pscustomobject]@{ Name='service_specific'; Program='r2ds.exe'; Service='SomeService'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Unknown' }
    [pscustomobject]@{ Name='status_inactive'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='Inactive'; Expect='Unknown' }
    [pscustomobject]@{ Name='remote_subnet'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='LocalSubnet'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Possible' }
    [pscustomobject]@{ Name='remote_scoped'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='10.0.0.0/8'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Possible' }
    [pscustomobject]@{ Name='interface_specific'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Ethernet'; Type='Any'; Status='OK'; Expect='Possible' }
    [pscustomobject]@{ Name='program_other'; Program='C:\Other\other.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='address_missing'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; Port='37016'; Profile='Any'; Active=@('Private'); Remote=$null; Local='Any'; Alias='Any'; Type='Any'; Status='OK'; Expect='Unknown' }
)
$out = foreach ($c in $cases) {
    $program = Get-PPProgram $c.Program
    $service = Get-PPService $c.Service
    $protocol = Get-PPProtocol $c.Protocol
    $port = Get-PPPort $c.Port
    $profile = Get-PPProfile $c.Profile $c.Active
    $remote = Get-PPAddress $c.Remote
    $local = Get-PPAddress $c.Local
    $interface = Get-PPInterface $c.Alias $c.Type
    $match = Get-PPMatch $program $service $protocol $port $profile $remote $local $interface $c.Status
    [pscustomobject]@{
        name = $c.Name; program = $program; service = $service
        protocol = $protocol; port = $port; profile = $profile
        remote = $remote; local = $local; interface = $interface
        match = $match; expect = $c.Expect
    }
}
$out | ConvertTo-Json -Depth 4 -Compress
"""
        result = run_powershell(pure + harness)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        if not result.stdout.strip():
            self.fail(result.stderr)
        rows = parse_last_json(result.stdout)
        self.assertEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(
                row["match"], row["expect"], row["name"]
            )
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(by_name["missing"]["program"], "Unknown")
        self.assertEqual(by_name["missing"]["port"], "Unknown")
        self.assertEqual(by_name["missing"]["remote"], "Unknown")
        self.assertEqual(by_name["missing"]["interface"], "Unknown")
        self.assertEqual(by_name["program_any"]["program"], "Any")
        self.assertEqual(by_name["port_multi"]["port"], "Match")
        self.assertEqual(by_name["port_range"]["port"], "Match")
        self.assertEqual(by_name["port_missing"]["port"], "Unknown")
        self.assertEqual(by_name["protocol_tcp"]["protocol"], "Other")
        self.assertEqual(by_name["profile_not"]["profile"], "Not")
        self.assertEqual(by_name["profile_list"]["profile"], "Applies")
        self.assertEqual(by_name["remote_subnet"]["remote"], "LocalSubnet")
        self.assertEqual(by_name["remote_scoped"]["remote"], "Scoped")
        self.assertEqual(
            by_name["interface_specific"]["interface"], "Specific"
        )
        self.assertEqual(by_name["program_other"]["program"], "Other")

    def test_policy_candidates_are_not_reachability(self):
        code = load_code()
        self.assertIn(
            "Policy candidates only; not proof of reachability.", code
        )
        self.assertNotIn("reachable =", code)
        self.assertNotIn("open =", code)
        self.assertIn("不解除", DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
