"""Check both retired entry points without executing a launcher, even on Windows."""
import ast
from pathlib import Path
import unittest

ENTRY = Path(__file__).resolve().parents[1] / "tools" / "pp_auto_angel_city"


class RetiredLauncherTests(unittest.TestCase):
    def test_python_only_exits(self):
        code = ast.parse(ENTRY.with_suffix(".py").read_text(encoding="utf-8"))
        self.assertIsNotNone(ast.get_docstring(code))
        expected = ast.parse('if __name__ == "__main__": raise SystemExit("D-049: retired. Private matches use the console only.")')
        self.assertEqual(ast.dump(ast.Module(body=code.body[1:], type_ignores=[])), ast.dump(expected))

    def test_shortcut_only_exits(self):
        lines = ENTRY.with_suffix(".cmd").read_text(encoding="ascii").splitlines()
        self.assertEqual(lines, ["@echo off", "echo D-049: retired. Private matches use the console only.", "exit /b 1"])


if __name__ == "__main__":
    unittest.main()
