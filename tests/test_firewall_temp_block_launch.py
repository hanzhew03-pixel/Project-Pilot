from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


def load_launcher():
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```powershell\r?\n(.*?)\r?\n```", text, re.S)
    if len(blocks) != 3:
        raise AssertionError("expected three PowerShell blocks")
    return blocks[0]


def extract_functions(launcher):
    command = launcher[
        launcher.index("function New-PPCommandText"):
        launcher.index("$attemptId = [guid]")
    ]
    outcome = launcher[
        launcher.index("function Get-PPOutcomeCode"):
        launcher.index("# 未来执行指令")
    ]
    return command, outcome


@unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
class FirewallTempBlockLaunchTests(unittest.TestCase):
    def run_harness(self, script):
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_outcome_code_mapping(self):
        launcher = load_launcher()
        _, outcome = extract_functions(launcher)
        with tempfile.TemporaryDirectory(prefix="pp_outcome_") as folder:
            cases = (
                ("ok", "PLAN_RESULT=ok|CLEANUP_STATUS=ok|RESIDUE=false", 0, 0),
                ("aborted", "PLAN_RESULT=aborted|CLEANUP_STATUS=ok|RESIDUE=false", 2, 2),
                ("residue", "PLAN_RESULT=cleanup_failed|CLEANUP_STATUS=residue|RESIDUE=true", 3, 3),
                ("unexpected_zero", "PLAN_RESULT=aborted|CLEANUP_STATUS=ok|RESIDUE=false", 0, 3),
                ("ok_wrong_exit", "PLAN_RESULT=ok|CLEANUP_STATUS=ok|RESIDUE=false", 2, 3),
            )
            lines = []
            for name, text, exit_code, expected in cases:
                path = Path(folder) / f"{name}.result"
                path.write_text(text, encoding="utf-8")
                lines.append(
                    f"$c = Get-PPOutcomeCode '{path}' {exit_code}; "
                    f'Write-Output "{name}=$c"'
                )
            missing = Path(folder) / "missing.result"
            lines.append(
                f"$c = Get-PPOutcomeCode '{missing}' 0; Write-Output \"missing=$c\""
            )
            out = self.run_harness(outcome + "\n" + "\n".join(lines))
            for name, _, _, expected in cases:
                self.assertIn(f"{name}={expected}", out)
            self.assertIn("missing=3", out)

    def test_start_process_quotes_padding_and_result_file(self):
        launcher = load_launcher()
        command_fn, outcome = extract_functions(launcher)
        with tempfile.TemporaryDirectory(prefix="pp_launch_") as folder:
            result_path = Path(folder) / "child.result"
            out_path = Path(folder) / "child.out"
            err_path = Path(folder) / "child.err"
            q_result = "'" + str(result_path).replace("'", "''") + "'"
            bodies = {
                "normal": (
                    "param([string]$AttemptId,[switch]$Apply)\n"
                    f"[IO.File]::WriteAllText({q_result}, "
                    "'PLAN_RESULT=ok|CLEANUP_STATUS=ok|RESIDUE=false')\n"
                    "Write-Output \"QUOTE='single' `\"double`\" ID=$AttemptId\"\n"
                    "exit 0\n"
                ),
                "aborted": (
                    "param([string]$AttemptId,[switch]$Apply)\n"
                    f"[IO.File]::WriteAllText({q_result}, "
                    "'PLAN_RESULT=aborted|CLEANUP_STATUS=ok|RESIDUE=false')\n"
                    "Write-Output 'QUOTE=\"double\" ''single'''\n"
                    "exit 2\n"
                ),
                "abnormal": (
                    "param([string]$AttemptId,[switch]$Apply)\n"
                    "Write-Output 'ABNORMAL'\n"
                    "exit 7\n"
                ),
                "unexpected_zero": (
                    "param([string]$AttemptId,[switch]$Apply)\n"
                    f"[IO.File]::WriteAllText({q_result}, "
                    "'PLAN_RESULT=aborted|CLEANUP_STATUS=ok|RESIDUE=false')\n"
                    "exit 0\n"
                ),
            }
            pad_len = max(len(body) for body in bodies.values())
            for name in list(bodies):
                pad = pad_len - len(bodies[name])
                bodies[name] += "#" + ("x" * pad) + "\n"
            self.assertEqual(len({len(body) for body in bodies.values()}), 1)
            for name, body in bodies.items():
                with self.subTest(name=name):
                    if result_path.exists():
                        result_path.unlink()
                    body_heredoc = "@'\n" + body + "'@"
                    script = (
                        command_fn + "\n" + outcome + "\n"
                        + "$id = [guid]::NewGuid().ToString('N')\n"
                        + "Write-Output \"PARENT_ID=$id\"\n"
                        + "$body = " + body_heredoc + "\n"
                        + "$commandText = New-PPCommandText $body $id\n"
                        + "$exe = Join-Path $env:SystemRoot "
                          "'System32\\WindowsPowerShell\\v1.0\\powershell.exe'\n"
                        + "$p = Start-Process -FilePath $exe -ArgumentList "
                          "@('-NoProfile','-NonInteractive','-Command',$commandText) "
                          "-Wait -PassThru -RedirectStandardOutput "
                          f"'{out_path}' -RedirectStandardError '{err_path}'\n"
                        + f"$code = Get-PPOutcomeCode '{result_path}' $($p.ExitCode)\n"
                        + "Write-Output \"CHILD_EXIT=$($p.ExitCode)\"\n"
                        + "Write-Output \"OUTCOME=$code\"\n"
                        + "Write-Output \"CMDLEN=$($commandText.Length)\"\n"
                    )
                    out = self.run_harness(script)
                    self.assertRegex(out, r"PARENT_ID=[0-9a-f]{32}")
                    expected = {"normal": 0, "aborted": 2,
                                "abnormal": 3, "unexpected_zero": 3}[name]
                    self.assertIn(f"OUTCOME={expected}", out)
                    if name != "normal":
                        self.assertNotIn("OUTCOME=0", out)
                    length_match = re.search(r"CMDLEN=(\d+)", out)
                    self.assertIsNotNone(length_match)
                    self.assertLess(int(length_match.group(1)), 32767)
                    self.assertTrue(out_path.exists())

    def test_launch_text_has_no_shell_or_environment_dependency(self):
        launcher = load_launcher()
        self.assertNotIn("cmd.exe", launcher)
        self.assertNotIn("PP_OWNER_TOKEN", launcher)
        self.assertNotIn("PP_ATTEMPT_RECORD", launcher)
        self.assertNotIn("Read-Host", launcher)
        self.assertNotIn("'-File'", launcher)
        self.assertIn("-Command", launcher)
        self.assertIn("New-PPCommandText", launcher)
        self.assertIn("Get-PPOutcomeCode", launcher)
        self.assertIn("expectedBodySha256", launcher)
        self.assertIn("git -C $repo show", launcher)
        self.assertIn("# $p = Start-Process", launcher)
        self.assertNotIn("\n$p = Start-Process", launcher)


if __name__ == "__main__":
    unittest.main()
