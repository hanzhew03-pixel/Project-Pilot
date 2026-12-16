import subprocess
import sys
import unittest
from pathlib import Path

from tools import pp_auto_angel_city as mod


class AutoAngelCityTests(unittest.TestCase):
    def test_steps_target_private_match_flow(self):
        names = [step[0] for step in mod.STEPS]
        self.assertEqual(
            names,
            [
                "select_multiplayer",
                "launch_northstar",
                "private_match",
                "map_tab",
                "angel_city",
                "start_match",
            ],
        )
        self.assertEqual(mod.STEPS[-1][3], None)

    def test_source_has_no_console_connect_commands(self):
        text = Path(mod.__file__).read_text(encoding="utf-8")
        self.assertNotIn("net_usesocketsforloopback", text)
        self.assertNotIn("connect 127.0.0.1", text)
        self.assertNotIn("SendInput", text)

    def test_dry_run_outputs_plan_without_launching(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, str(root / "tools" / "pp_auto_angel_city.py"), "--dry-run"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("angel_city", result.stdout)
        self.assertIn("start_match", result.stdout)
        self.assertIn("wait_log", result.stdout)


if __name__ == "__main__":
    unittest.main()
