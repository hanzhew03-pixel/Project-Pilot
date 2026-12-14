import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "northstar" / "mods" / "ProjectPilot.Observation"
MANIFEST = MOD / "mod.json"
ENTRY = MOD / "mod" / "scripts" / "vscripts" / "pp_observation.gnut"


class ObservationScaffoldTests(unittest.TestCase):
    def test_manifest_is_server_only_and_does_not_autostart(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(data["Name"], "ProjectPilot.Observation")
        self.assertEqual(len(data["Scripts"]), 1)
        script = data["Scripts"][0]
        self.assertEqual(script["Path"], "pp_observation.gnut")
        self.assertEqual(script["RunOn"], "SERVER && MP")
        self.assertEqual(script["ServerCallback"], {"After": "PP_Observation_Init"})
        self.assertNotIn("ConCommands", data)

    def test_entry_exists_and_is_empty(self):
        text = ENTRY.read_text(encoding="utf-8")
        self.assertIn("PP_Observation_Init", text)
        for forbidden in ("thread ", "while ", "GetOrigin", "GetPlayerArray",
                          "GetInputAxis", "printl", "printt", "NS_WriteFile"):
            self.assertNotIn(forbidden, text)

    def test_scaffold_is_not_in_game_install(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        target = MOD / "mod" / "scripts" / "vscripts" / data["Scripts"][0]["Path"]
        self.assertTrue(target.is_file())
        self.assertFalse(str(MOD).lower().startswith("d:\\steam\\"))


if __name__ == "__main__":
    unittest.main()
