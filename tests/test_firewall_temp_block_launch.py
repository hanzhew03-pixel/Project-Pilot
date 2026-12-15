from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def load_launcher():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected three PowerShell blocks")
    return blocks[0]


@unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
class FirewallTempBlockLaunchTests(unittest.TestCase):
    def test_outcome_code_mapping(self):
        launcher = load_launcher()
        outcome = launcher[
            launcher.index("function Get-PPOutcomeCode"):
            launcher.index("# 当前暂停真实操作")
        ]
        script = outcome + "\n" + "\n".join(
            f"$c = Get-PPOutcomeCode {code}; Write-Output \"{code}=$c\""
            for code in (20, 21, 22, 0, 7, 1)
        )
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=30,
            creationflags=CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for code in (20, 21, 22):
            self.assertIn(f"{code}={code}", result.stdout)
        for code in (0, 7, 1):
            self.assertIn(f"{code}=22", result.stdout)

    def test_launch_text_has_no_shell_path_or_result_file(self):
        launcher = load_launcher()
        self.assertNotIn("C:" + "\\" + "Users" + "\\", launcher)
        self.assertNotIn("cmd.exe", launcher)
        self.assertNotIn("PP_OWNER_TOKEN", launcher)
        self.assertNotIn("PP_ATTEMPT_RECORD", launcher)
        self.assertNotIn("Read-Host", launcher)
        self.assertNotIn("'-File'", launcher)
        self.assertNotIn(".result", launcher)
        self.assertIn("git rev-parse --show-toplevel", launcher)
        self.assertIn("expectedBodySha256", launcher)
        self.assertIn("Get-PPOutcomeCode", launcher)
        self.assertIn("New-PPCommandText", launcher)
        self.assertIn("-Command", launcher)
        self.assertIn("# $p = Start-Process", launcher)
        self.assertNotIn("\n$p = Start-Process", launcher)


if __name__ == "__main__":
    unittest.main()
