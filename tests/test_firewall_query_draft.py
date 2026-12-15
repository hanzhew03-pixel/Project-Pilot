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
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
requires_powershell = unittest.skipUnless(
    POWERSHELL, "PowerShell runtime unavailable"
)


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


def load_query(code):
    start = code.index("# BEGIN READ-ONLY QUERY")
    end = code.index("# END READ-ONLY QUERY")
    return code[start:end]


def run_powershell(script):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=CREATE_NO_WINDOW,
    )


def parse_last_json(stdout):
    decoder = json.JSONDecoder()
    for start, char in enumerate(stdout):
        if char not in "[{":
            continue
        try:
            value, _ = decoder.raw_decode(stdout[start:])
            return value
        except json.JSONDecodeError:
            continue
    raise AssertionError("no JSON output: " + stdout[-500:])


BASE_MOCKS = r"""
function Get-NetFirewallProfile { param($PolicyStore) [pscustomobject]@{ Name='Private'; Enabled='True'; DefaultInboundAction='Block' } }
function Get-NetConnectionProfile { [pscustomobject]@{ NetworkCategory='Private' } }
function Get-NetFirewallRule { param($PolicyStore,$Direction,$Enabled) [pscustomobject]@{ Enabled='True'; PrimaryStatus='OK'; EnforcementStatus='Full'; Action='Allow'; Profile='Private' } }
function Get-NetFirewallApplicationFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ Program='C:\Apps\NorthstarLauncher.exe' } }
function Get-NetFirewallServiceFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ Service='Any' } }
function Get-NetFirewallPortFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ Protocol='UDP'; LocalPort=37016; RemotePort='Any' } }
function Get-NetFirewallAddressFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ RemoteAddress='Any'; LocalAddress='Any' } }
function Get-NetFirewallInterfaceFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ InterfaceAlias='Any' } }
function Get-NetFirewallInterfaceTypeFilter { param($AssociatedNetFirewallRule) [pscustomobject]@{ InterfaceType='Any' } }
"""


def run_scenario(mocks):
    code = load_code()
    script = load_pure(code) + "\n" + mocks + "\n" + load_query(code)
    result = run_powershell(script)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    return parse_last_json(result.stdout)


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
        self.assertNotIn("definite", lower)
        allowed = {
            "Get-NetFirewallProfile", "Get-NetConnectionProfile",
            "Get-NetFirewallRule", "Get-NetFirewallApplicationFilter",
            "Get-NetFirewallServiceFilter", "Get-NetFirewallPortFilter",
            "Get-NetFirewallAddressFilter", "Get-NetFirewallInterfaceFilter",
            "Get-NetFirewallInterfaceTypeFilter",
        }
        self.assertEqual(set(re.findall(r"\bGet-Net[A-Za-z]+\b", code)), allowed)
        self.assertIn("query_state", code)
        self.assertIn("EnforcementStatus", code)
        self.assertIn("RemotePort", code)

    def test_command_line_has_room(self):
        code = load_code()
        crlf = code.replace("\r\n", "\n").replace("\n", "\r\n")
        encoded = base64.b64encode(
            crlf.encode("utf-16-le")
        ).decode("ascii")
        full = "-NoProfile -EncodedCommand " + encoded
        self.assertLess(len(code), 11_000)
        self.assertLess(len(full), 29_000)
        self.assertGreaterEqual(32767 - len(full), 4_000)
        self.assertLess(len("-NoProfile -Command " + code), 20_000)

    @requires_powershell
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
            creationflags=CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SYNTAX_OK", result.stdout)

    @requires_powershell
    def test_pure_classifiers_with_synthetic_objects(self):
        code = load_code()
        pure = load_pure(code)
        harness = r"""
$cases = @(
    [pscustomobject]@{ Name='missing'; On=$null; Primary=$null; Enforcement=$null; Program=$null; Service=$null; Protocol=$null; LocalPort=$null; RemotePort=$null; Profile=$null; Active=@(); Remote=$null; Local=$null; Alias=$null; Type=$null; Expect='Unknown' }
    [pscustomobject]@{ Name='server_candidate'; On='True'; Primary='OK'; Enforcement='Full'; Program='C:\Apps\NorthstarLauncher.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Possible' }
    [pscustomobject]@{ Name='program_any'; On='True'; Primary='OK'; Enforcement='Full'; Program='Any'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Possible' }
    [pscustomobject]@{ Name='program_other'; On='True'; Primary='OK'; Enforcement='Full'; Program='C:\Other\other.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='service_specific'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='SomeService'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='protocol_unknown'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='RPC'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='protocol_tcp'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='TCP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='port_multi'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='17'; LocalPort='37015,37016'; RemotePort='Any'; Profile='Any'; Active=@('Public'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Possible' }
    [pscustomobject]@{ Name='port_range'; On='True'; Primary='OK'; Enforcement='Full'; Program='Titanfall2.exe'; Service='Any'; Protocol='UDP'; LocalPort='37000-37100'; RemotePort='Any'; Profile='Any'; Active=@('Domain'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Possible' }
    [pscustomobject]@{ Name='port_other'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37017'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='port_reversed'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='40000-30000'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='port_over'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='70000'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='port_missing'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort=$null; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='rport_restricted'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='12345'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Possible' }
    [pscustomobject]@{ Name='rport_bad'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='70000-80000'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='profile_any_empty'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@(); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='profile_not'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Public'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='profile_unknown_active'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Public'; Active=@('Unknown'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='enabled_false'; On='False'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='NotRelevant' }
    [pscustomobject]@{ Name='enabled_unknown'; On='NotConfigured'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='status_none'; On='True'; Primary='OK'; Enforcement='None'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='remote_missing'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote=$null; Local='Any'; Alias='Any'; Type='Any'; Expect='Unknown' }
    [pscustomobject]@{ Name='interface_missing'; On='True'; Primary='OK'; Enforcement='Full'; Program='r2ds.exe'; Service='Any'; Protocol='UDP'; LocalPort='37016'; RemotePort='Any'; Profile='Any'; Active=@('Private'); Remote='Any'; Local='Any'; Alias=$null; Type='Any'; Expect='Unknown' }
)
$out = foreach ($c in $cases) {
    $on = Get-PPOn $c.On
    $stat = Get-PPStat $c.Primary $c.Enforcement
    $prog = Get-PPProg $c.Program
    $svc = Get-PPSvc $c.Service
    $proto = Get-PPProto $c.Protocol
    $port = Get-PPPort $c.LocalPort
    $rport = Get-PPRPort $c.RemotePort
    $prof = Get-PPProf $c.Profile $c.Active
    $remote = Get-PPAddr $c.Remote
    $local = Get-PPAddr $c.Local
    $iface = Get-PPIface $c.Alias $c.Type
    $match = Get-PPMatch $on $stat $prog $svc $proto $port $rport $prof $remote $local $iface
    [pscustomobject]@{
        name=$c.Name; on=$on; stat=$stat; prog=$prog; svc=$svc
        proto=$proto; port=$port; rport=$rport; prof=$prof
        remote=$remote; local=$local; iface=$iface
        match=$match; expect=$c.Expect
    }
}
$out | ConvertTo-Json -Depth 4 -Compress
"""
        result = run_powershell(pure + harness)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = parse_last_json(result.stdout)
        self.assertEqual(len(rows), 23)
        for row in rows:
            self.assertEqual(row["match"], row["expect"], row["name"])
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(by_name["missing"]["prog"], "Unknown")
        self.assertEqual(by_name["missing"]["port"], "Unknown")
        self.assertEqual(by_name["missing"]["remote"], "Unknown")
        self.assertEqual(by_name["missing"]["iface"], "Unknown")
        self.assertEqual(by_name["server_candidate"]["match"], "Possible")
        self.assertEqual(by_name["program_any"]["match"], "Possible")
        self.assertEqual(by_name["protocol_unknown"]["proto"], "Unknown")
        self.assertEqual(by_name["protocol_tcp"]["proto"], "Other")
        self.assertEqual(by_name["port_reversed"]["port"], "Unknown")
        self.assertEqual(by_name["port_over"]["port"], "Unknown")
        self.assertEqual(by_name["rport_restricted"]["rport"], "Restricted")
        self.assertEqual(by_name["rport_bad"]["rport"], "Unknown")
        self.assertEqual(by_name["profile_any_empty"]["prof"], "Unknown")
        self.assertEqual(by_name["profile_not"]["prof"], "Not")
        self.assertEqual(by_name["profile_unknown_active"]["prof"], "Unknown")
        self.assertEqual(by_name["enabled_false"]["on"], "Disabled")
        self.assertEqual(by_name["enabled_unknown"]["on"], "Unknown")
        self.assertEqual(by_name["status_none"]["stat"], "Unknown")

    @requires_powershell
    def test_summary_flow_success_and_mapping(self):
        data = run_scenario(BASE_MOCKS)
        self.assertTrue(data["query_ok"])
        self.assertEqual(data["query_state"], "ok")
        self.assertEqual(data["enabled_inbound_rules"], 1)
        self.assertEqual(data["allow"]["possible"], 1)
        self.assertEqual(data["allow"]["unknown"], 0)
        self.assertNotIn("definite", data["allow"])
        self.assertEqual(data["profiles"][0]["name"], "Private")
        self.assertEqual(data["profiles"][0]["enabled"], "Enabled")
        self.assertEqual(data["profiles"][0]["default_inbound"], "Block")
        self.assertNotIn("C:\\Apps", json.dumps(data))

        true_rule = (
            "function Get-NetFirewallRule { param($PolicyStore,$Direction,$Enabled) "
            "[pscustomobject]@{Enabled='True';PrimaryStatus='OK';"
            "EnforcementStatus='Full';Action='Allow';Profile='Private'} }"
        )
        false_rule = true_rule.replace("Enabled='True'", "Enabled='False'")
        data = run_scenario(BASE_MOCKS + "\n" + false_rule)
        self.assertTrue(data["query_ok"])
        self.assertEqual(data["query_state"], "ok")
        self.assertEqual(data["allow"]["not_relevant"], 1)
        self.assertEqual(data["allow"]["possible"], 0)

        remote_rule = (
            "function Get-NetFirewallPortFilter "
            "{ param($AssociatedNetFirewallRule) "
            "[pscustomobject]@{Protocol='UDP';LocalPort=37016;"
            "RemotePort='12345'} }"
        )
        data = run_scenario(BASE_MOCKS + "\n" + remote_rule)
        self.assertTrue(data["query_ok"])
        self.assertEqual(data["query_state"], "ok")
        self.assertEqual(data["allow"]["possible"], 1)

        profile_override = (
            "function Get-NetFirewallProfile { param($PolicyStore) "
            "[pscustomobject]@{Name='WeirdNetwork';Enabled='NotConfigured';"
            "DefaultInboundAction='Mystery'} }"
        )
        data = run_scenario(BASE_MOCKS + "\n" + profile_override)
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "incomplete")
        row = data["profiles"][0]
        self.assertEqual(row["name"], "Unknown")
        self.assertEqual(row["enabled"], "Unknown")
        self.assertEqual(row["default_inbound"], "Unknown")
        self.assertIn("profile_field_unknown", data["gaps"])
        dump = json.dumps(data)
        self.assertNotIn("WeirdNetwork", dump)
        self.assertNotIn("Mystery", dump)

        active_override = (
            "function Get-NetConnectionProfile { "
            "[pscustomobject]@{NetworkCategory='WeirdCategory'} }"
        )
        rule_override = true_rule.replace(
            "Action='Allow';Profile='Private'",
            "Action='Allow';Profile='Any'",
        )
        data = run_scenario(
            BASE_MOCKS + "\n" + active_override + "\n" + rule_override
        )
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "incomplete")
        self.assertEqual(data["active_profiles"], ["Unknown"])
        self.assertEqual(data["allow"]["possible"], 1)
        self.assertNotIn("WeirdCategory", json.dumps(data))

    @requires_powershell
    def test_summary_flow_incomplete_and_failure(self):
        cases = (
            (
                "missing",
                "function Get-NetFirewallApplicationFilter "
                "{ param($AssociatedNetFirewallRule) @() }",
                "application_filter_missing",
            ),
            (
                "multiple",
                "function Get-NetFirewallApplicationFilter "
                "{ param($AssociatedNetFirewallRule) @("
                "[pscustomobject]@{Program='C:\\A\\one.exe'},"
                "[pscustomobject]@{Program='C:\\B\\two.exe'}) }",
                "application_filter_multiple",
            ),
        )
        for name, override, gap in cases:
            with self.subTest(name=name):
                data = run_scenario(BASE_MOCKS + "\n" + override)
                self.assertFalse(data["query_ok"])
                self.assertEqual(data["query_state"], "incomplete")
                self.assertEqual(data["allow"]["unknown"], 1)
                self.assertEqual(data["allow"]["possible"], 0)
                self.assertIn(gap, data["gaps"])

        for name, override in (
            (
                "protocol",
                "function Get-NetFirewallPortFilter "
                "{ param($AssociatedNetFirewallRule) "
                "[pscustomobject]@{Protocol='RPC';LocalPort=37016;"
                "RemotePort='Any'} }",
            ),
            (
                "port",
                "function Get-NetFirewallPortFilter "
                "{ param($AssociatedNetFirewallRule) "
                "[pscustomobject]@{Protocol='UDP';LocalPort='40000-30000';"
                "RemotePort='Any'} }",
            ),
        ):
            with self.subTest(name=name):
                data = run_scenario(BASE_MOCKS + "\n" + override)
                self.assertFalse(data["query_ok"])
                self.assertEqual(data["query_state"], "incomplete")
                self.assertEqual(data["allow"]["unknown"], 1)
                self.assertEqual(data["allow"]["not_relevant"], 0)

        true_rule = (
            "function Get-NetFirewallRule { param($PolicyStore,$Direction,$Enabled) "
            "[pscustomobject]@{Enabled='True';PrimaryStatus='OK';"
            "EnforcementStatus='Full';Action='Allow';Profile='Private'} }"
        )
        unknown_rule = true_rule.replace(
            "Enabled='True'", "Enabled='NotConfigured'"
        )
        data = run_scenario(BASE_MOCKS + "\n" + unknown_rule)
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "incomplete")
        self.assertEqual(data["allow"]["unknown"], 1)

        none_rule = true_rule.replace(
            "EnforcementStatus='Full'", "EnforcementStatus='None'"
        )
        data = run_scenario(BASE_MOCKS + "\n" + none_rule)
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "incomplete")
        self.assertEqual(data["allow"]["unknown"], 1)

        data = run_scenario(
            BASE_MOCKS + "\nfunction Get-NetConnectionProfile { @() }"
        )
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "failed")
        self.assertEqual(data["failure"], "active_profile_empty")
        self.assertNotIn("allow", data)

        data = run_scenario(
            BASE_MOCKS
            + "\nfunction Get-NetFirewallProfile { param($PolicyStore) @() }"
        )
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "failed")
        self.assertEqual(data["failure"], "profile_query_empty")
        self.assertNotIn("allow", data)

        data = run_scenario(
            BASE_MOCKS
            + "\nfunction Get-NetConnectionProfile { "
            "throw 'raw_synthetic_active_failure' }"
        )
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "failed")
        self.assertEqual(data["failure"], "unexpected_query_failure")
        self.assertNotIn("allow", data)
        self.assertNotIn(
            "raw_synthetic_active_failure", json.dumps(data)
        )

        exception = (
            "function Get-NetFirewallRule { param($PolicyStore,$Direction,$Enabled) "
            "throw 'raw_synthetic_rule_failure' }"
        )
        data = run_scenario(BASE_MOCKS + "\n" + exception)
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "failed")
        self.assertEqual(data["failure"], "unexpected_query_failure")
        self.assertNotIn("allow", data)
        self.assertNotIn("raw_synthetic_rule_failure", json.dumps(data))

        filter_exception = (
            "function Get-NetFirewallApplicationFilter "
            "{ param($AssociatedNetFirewallRule) "
            "throw 'raw_synthetic_filter_failure' }"
        )
        data = run_scenario(BASE_MOCKS + "\n" + filter_exception)
        self.assertFalse(data["query_ok"])
        self.assertEqual(data["query_state"], "failed")
        self.assertEqual(data["failure"], "filter_query_failed")
        self.assertNotIn("allow", data)
        self.assertNotIn("raw_synthetic_filter_failure", json.dumps(data))

    def test_policy_candidates_are_not_reachability(self):
        code = load_code()
        self.assertIn("Candidates only; not reachability.", code)
        self.assertNotIn("reachable =", code)
        self.assertNotIn("open =", code)
        self.assertIn("不能证明", DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
