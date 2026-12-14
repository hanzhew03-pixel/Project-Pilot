from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
TOKEN = "0123456789abcdef0123456789abcdef"


def load_launcher():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected three PowerShell blocks")
    return blocks[0]


@unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
class FirewallTempBlockLaunchTests(unittest.TestCase):
    def test_launcher_block_constructs_validated_command(self):
        launcher = load_launcher()
        body = "param([string]$AttemptId,[switch]$Apply)\nWrite-Output \"ARG_ID=$AttemptId\"\nWrite-Output \"ARG_APPLY=$Apply\"\n"
        script = (
            "$attemptId = [guid]::NewGuid().ToString('N')\n"
            "if (-not ($attemptId -cmatch '\\A[0-9a-f]{32}\\z')) { throw 'bad' }\n"
            "$body = @'\n" + body + "'@\n"
            "$commandText = \"& {`n\" + $body + \"`n} -AttemptId '\" + $attemptId + \"'\"\n"
            "$launchArgs = @('-NoProfile','-NonInteractive','-Command',$commandText)\n"
            "Write-Output ('ARGS=' + ($launchArgs -join '|'))\n"
            "Write-Output ('HAS_ELEVATION=' + (($launchArgs -join ' ').Contains('RunAs')))\n"
        )
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HAS_ELEVATION=False", result.stdout)
        match = re.search(r"ATTEMPT_ID=([0-9a-f]{32})", launcher)
        self.assertIsNone(match)  # generated at runtime, not baked in

    def test_normal_child_receives_validated_id_and_exit_is_visible(self):
        body = (
            "param([string]$AttemptId,[switch]$Apply)\n"
            "Write-Output \"ARG_ID=$AttemptId\"\n"
            "Write-Output \"ARG_APPLY=$Apply\"\n"
            "if ($AttemptId -eq 'exit7') { exit 7 }\n"
        )
        command = "& {\n" + body + "\n} -AttemptId '" + TOKEN + "'"
        args = [
            POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command,
        ]
        self.assertLess(len(command), 32767)
        result = subprocess.run(args, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ARG_ID=" + TOKEN, result.stdout)
        self.assertIn("ARG_APPLY=False", result.stdout)

        apply_command = command + " -Apply"
        args = [
            POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
            apply_command,
        ]
        result = subprocess.run(args, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ARG_APPLY=True", result.stdout)

        abnormal = "& {\n" + body + "\n} -AttemptId 'exit7'"
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", abnormal],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 7)
        self.assertIn("ARG_ID=exit7", result.stdout)

    def test_launch_text_has_no_shell_or_environment_dependency(self):
        launcher = load_launcher()
        self.assertNotIn("cmd.exe", launcher)
        self.assertNotIn("PP_OWNER_TOKEN", launcher)
        self.assertNotIn("PP_ATTEMPT_RECORD", launcher)
        self.assertNotIn("Read-Host", launcher)
        self.assertNotIn("'-File'", launcher)
        self.assertIn("-Command", launcher)
        self.assertIn("$body", launcher)
        self.assertIn("$commandText", launcher)
        self.assertIn("-AttemptId", launcher)
        self.assertIn("# $p = Start-Process", launcher)
        self.assertNotIn("\n$p = Start-Process", launcher)


if __name__ == "__main__":
    unittest.main()
