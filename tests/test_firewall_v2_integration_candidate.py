"""Static diff and PowerShell AST checks for the pinned offline v2 integration candidate."""
import hashlib
from pathlib import Path
import re
import tempfile
import unittest

from tests import test_firewall_temp_block_ps as ps_test

ROOT = Path(__file__).resolve().parents[1]
LOCKED_DOC = ROOT / "docs" / "firewall_temp_block_plan.md"
REVIEWED_DOC = ROOT / "docs" / "firewall_v2_candidate.md"
CANDIDATE_DOC = ROOT / "docs" / "firewall_v2_integration_candidate.md"
POWERSHELL = ps_test.POWERSHELL

OLD_EXIT_BLOCK = """$exitCode = 22
if ($createStarted -and $planResult -eq 'ok' -and $cleanup -eq 'ok' -and $residue -eq 'false') {
    $exitCode = 20
} elseif ($planResult -eq 'aborted' -and
    $cleanup -in @('ok', 'nothing_to_remove') -and $residue -eq 'false') {
    $exitCode = 21
}"""

OLD_PARENT_FUNC = """function Get-PPOutcomeCode {
    param([int]$ExitCode)
    if ($ExitCode -in @(20, 21, 22)) { return $ExitCode }
    return 22
}"""

OLD_PARENT_TAIL = """# 当前暂停真实操作；仅审查通过并另行确认后才可提权唯一该进程：
# $exe = Join-Path $env:SystemRoot 'System32\\WindowsPowerShell\\v1.0\\powershell.exe'
# $p = Start-Process -FilePath $exe -Verb RunAs -ArgumentList $launchArgs -PassThru
# $p.WaitForExit()
# $outcome = Get-PPOutcomeCode $p.ExitCode
# exit $outcome"""

NEW_PARENT_TAIL = "\n".join([
    "# 本候选未授权执行；提权启动部分保持注释禁用。仅审查通过并另行确认后才可提权唯一该进程：",
    "# 显式绑定 v2；等待与退出码必须来自同一进程；任何失败/异常保持 unknown；只输出阶段提示，不作为退出码：",
    "# $exe = Join-Path $env:SystemRoot 'System32\\WindowsPowerShell\\v1.0\\powershell.exe'",
    "# $p = $null",
    "# $completed = $false",
    "# $code = $null",
    "# $hint = 'unknown'",
    "# try {",
    "#     $p = Start-Process -FilePath $exe -Verb RunAs -ArgumentList $launchArgs -PassThru",
    "#     if ($null -ne $p) { $p.WaitForExit(); $completed = $true; $code = $p.ExitCode }",
    "# } catch {",
    "#     $completed = $false; $code = $null",
    "# }",
    "# $hint = Get-PPDiagnosticHint $launchVersion $completed $code",
    '# Write-Output "HINT=$hint"',
])


def extract_blocks(path):
    text = path.read_text(encoding="utf-8")
    return re.findall(r"```powershell\n(.*?)\n```", text, re.S)


def normalize(block):
    return block.replace("\r\n", "\n").strip()


def digest(block):
    data = normalize(block).encode("utf-8")
    return len(data), hashlib.sha256(data).hexdigest()


def extract_named_function(block, name):
    start = block.index("function " + name + " {")
    end = block.index("\n}", start) + 2
    return block[start:end]


class CandidateStaticDiffTests(unittest.TestCase):
    def test_candidate_blocks_match_reviewed_functions_and_baseline_diff(self):
        locked_blocks = extract_blocks(LOCKED_DOC)
        reviewed_blocks = extract_blocks(REVIEWED_DOC)
        candidate_blocks = extract_blocks(CANDIDATE_DOC)
        self.assertEqual(len(locked_blocks), 3)
        self.assertEqual(len(reviewed_blocks), 1)
        self.assertEqual(len(candidate_blocks), 3)

        code_func = extract_named_function(
            reviewed_blocks[0], "Get-PPDiagnosticCode"
        )
        hint_func = extract_named_function(
            reviewed_blocks[0], "Get-PPDiagnosticHint"
        )

        # Recovery block is byte-for-byte identical to the locked baseline.
        self.assertEqual(candidate_blocks[2], locked_blocks[2])
        self.assertEqual(
            digest(candidate_blocks[2]), digest(locked_blocks[2])
        )

        # Main block changes only by inserting the reviewed code function and
        # replacing the old 20/21/22 classification call.
        expected_main = locked_blocks[1].replace(
            OLD_EXIT_BLOCK,
            code_func
            + "\n$exitCode = Get-PPDiagnosticCode "
            "$createStarted $planResult $reason $cleanup $residue",
        )
        self.assertEqual(candidate_blocks[1], expected_main)
        self.assertIn(code_func, candidate_blocks[1])
        self.assertNotIn(OLD_EXIT_BLOCK, candidate_blocks[1])
        self.assertIn(
            "$exitCode = Get-PPDiagnosticCode "
            "$createStarted $planResult $reason $cleanup $residue",
            candidate_blocks[1],
        )

        # Parent block changes only by candidate path/hash, v2 binding, the
        # reviewed hint function and the disabled same-process wait section.
        parent = locked_blocks[0]
        self.assertEqual(parent.count(OLD_PARENT_FUNC), 1)
        self.assertEqual(parent.count(OLD_PARENT_TAIL), 1)
        main_sha = digest(candidate_blocks[1])[1]
        expected_parent = parent.replace(
            "':docs/firewall_temp_block_plan.md'",
            "':docs/firewall_v2_integration_candidate.md'",
        ).replace(
            "$expectedBodySha256 = '<MAIN_BODY_SHA256>'",
            "$expectedBodySha256 = '" + main_sha + "'",
        ).replace(
            OLD_PARENT_FUNC, hint_func
        ).replace(
            OLD_PARENT_TAIL, NEW_PARENT_TAIL
        )
        needle = (
            "if ($sha -ne $expectedBodySha256.ToLowerInvariant()) "
            "{ throw 'body_hash_mismatch' }\n"
        )
        self.assertEqual(expected_parent.count(needle), 1)
        expected_parent = expected_parent.replace(
            needle, needle + "$launchVersion = 'v2'\n"
        )
        self.assertEqual(candidate_blocks[0], expected_parent)
        self.assertIn(hint_func, candidate_blocks[0])
        self.assertNotIn(OLD_PARENT_FUNC, candidate_blocks[0])
        self.assertIn("$launchVersion = 'v2'", candidate_blocks[0])
        self.assertIn(
            "$expectedBodySha256 = '" + main_sha + "'",
            candidate_blocks[0],
        )
        self.assertIn(
            "':docs/firewall_v2_integration_candidate.md'",
            candidate_blocks[0],
        )
        self.assertNotRegex(candidate_blocks[0], r"(?m)^\s*exit\b")
        for line in candidate_blocks[0].splitlines():
            if "Start-Process" in line:
                self.assertTrue(line.lstrip().startswith("#"), line)
        self.assertIn("# $hint = Get-PPDiagnosticHint $launchVersion $completed $code",
                      candidate_blocks[0])
        self.assertIn('# Write-Output "HINT=$hint"', candidate_blocks[0])
        self.assertIn("$p.WaitForExit(); $completed = $true; $code = $p.ExitCode",
                      candidate_blocks[0])

        # Candidate review draft must be explicitly non-executable/unapproved.
        text = CANDIDATE_DOC.read_text(encoding="utf-8")
        self.assertIn("未授权执行", text)
        self.assertIn("R-004-40 hold", text)
        self.assertNotIn("<MAIN_BODY_SHA256>", text)
        self.assertIn("<LOCKED_COMMIT>", candidate_blocks[0])

    def test_locked_inputs_remain_pinned(self):
        locked_blocks = extract_blocks(LOCKED_DOC)
        self.assertEqual(
            digest(locked_blocks[1])[1],
            "3827fc7be68965b7b68259e61e63498b625c5faeab79c86b11b77ea0998586f3",
        )
        self.assertEqual(
            digest(locked_blocks[2])[1],
            "c603b1cbd88555f2c86aa0dbb38afdc9bac2a1f69247839d64a2ee85fc898464",
        )

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_powershell_ast_parses_all_three_candidate_blocks(self):
        blocks = extract_blocks(CANDIDATE_DOC)
        with tempfile.TemporaryDirectory(prefix="pp_candidate_ast_") as folder:
            paths = []
            for index, block in enumerate(blocks, start=1):
                path = Path(folder) / f"block{index}.ps1"
                path.write_text(block, encoding="utf-8")
                paths.append(str(path))
            quoted = ",".join(ps_test.ps_quote(path) for path in paths)
            script = (
                "$ErrorActionPreference = 'Stop'\n"
                "$paths = @(" + quoted + ")\n"
                "$i = 0\n"
                "foreach ($p in $paths) {\n"
                "    $i++\n"
                "    $text = [IO.File]::ReadAllText($p)\n"
                "    $tokens = $null; $errors = $null\n"
                "    $ast = [System.Management.Automation.Language.Parser]::"
                "ParseInput($text, [ref]$tokens, [ref]$errors)\n"
                "    $funcs = @($ast.FindAll({ param($n) "
                "$n -is [System.Management.Automation.Language.FunctionDefinitionAst] "
                "}, $true) | ForEach-Object { $_.Name })\n"
                "    $cmds = @($ast.FindAll({ param($n) "
                "$n -is [System.Management.Automation.Language.CommandAst] "
                "}, $true) | ForEach-Object { $_.GetCommandName() } | "
                "Where-Object { $_ })\n"
                "    $hasExit = $null -ne $ast.Find({ param($n) "
                "$n -is [System.Management.Automation.Language.ExitStatementAst] "
                "}, $true)\n"
                "    Write-Output ('BLOCK=' + $i + ' ERRORS=' + $errors.Count + "
                "' FUNCS=' + ($funcs -join ',') + "
                "' START=' + ($cmds -contains 'Start-Process') + "
                "' EXIT=' + $hasExit)\n"
                "}\n"
            )
            result = ps_test.run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 3)
        parsed = {}
        for line in lines:
            parts = dict(item.split("=", 1) for item in line.split(" ") if "=" in item)
            parsed[int(parts["BLOCK"])] = parts
        for index in (1, 2, 3):
            self.assertEqual(parsed[index]["ERRORS"], "0")
        parent_funcs = parsed[1]["FUNCS"].split(",")
        self.assertIn("Get-PPDiagnosticHint", parent_funcs)
        self.assertNotIn("Get-PPOutcomeCode", parent_funcs)
        self.assertEqual(parsed[1]["START"], "False")
        self.assertEqual(parsed[1]["EXIT"], "False")
        # Positive control: exit is a statement, not a command.
        self.assertEqual(parsed[2]["EXIT"], "True")
        main_funcs = parsed[2]["FUNCS"].split(",")
        self.assertIn("Get-PPDiagnosticCode", main_funcs)
        recovery_funcs = parsed[3]["FUNCS"].split(",")
        self.assertIn("Test-PPRecoveryRule", recovery_funcs)


if __name__ == "__main__":
    unittest.main()
