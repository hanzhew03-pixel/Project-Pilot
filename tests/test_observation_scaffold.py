import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "northstar" / "mods" / "ProjectPilot.Observation"
MANIFEST = MOD / "mod.json"
ENTRY = MOD / "mod" / "scripts" / "vscripts" / "pp_observation.gnut"

EXPECTED_COMMANDS = {
    "pp_clock_start": ("PP_Clock_StartCommand", "SERVER"),
    "pp_clock_stop": ("PP_Clock_StopCommand", "SERVER"),
}
HELP_STRING = "Project Pilot: clock sampling is not enabled."


class ObservationScaffoldTests(unittest.TestCase):
    def load_manifest(self):
        return json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_manifest_command_whitelist_and_server_context(self):
        data = self.load_manifest()
        self.assertNotIn("ConVars", data)
        commands = data["ConCommands"]
        self.assertEqual(len(commands), 2)
        self.assertEqual(
            [command["Name"] for command in commands],
            list(EXPECTED_COMMANDS),
        )

        actual = {}
        for command in commands:
            self.assertEqual(
                set(command),
                {"Name", "Function", "Context", "HelpString"},
            )
            self.assertNotIn("Flags", command)
            self.assertEqual(command["HelpString"], HELP_STRING)
            actual[command["Name"]] = (
                command["Function"], command["Context"]
            )
        self.assertEqual(actual, EXPECTED_COMMANDS)

    def test_manifest_script_is_server_only_and_does_not_autostart(self):
        data = self.load_manifest()
        scripts = data["Scripts"]
        self.assertEqual(len(scripts), 1)
        script = scripts[0]
        self.assertEqual(set(script), {"Path", "RunOn", "ServerCallback"})
        self.assertEqual(script["Path"], "pp_observation.gnut")
        self.assertEqual(script["RunOn"], "SERVER && MP")
        self.assertEqual(
            script["ServerCallback"], {"After": "PP_Observation_Init"}
        )
        self.assertNotIn("ClientCallback", script)

    def test_entry_signatures_and_fixed_disabled_markers(self):
        text = ENTRY.read_text(encoding="utf-8")
        self.assertRegex(
            text, r"void function PP_Observation_Init\(\)\s*\{"
        )
        self.assertRegex(
            text, r"void function PP_Clock_StartCommand\(\)\s*\{"
        )
        self.assertRegex(
            text, r"void function PP_Clock_StopCommand\(\)\s*\{"
        )
        self.assertNotRegex(
            text, r"void function PP_Clock_(Start|Stop)Command\([^)]"
        )

        self.assertIn(
            'printl( "PP_CLOCK_CMD_V1 command=pp_clock_start enabled=0" )',
            text,
        )
        self.assertIn(
            'printl( "PP_CLOCK_CMD_V1 command=pp_clock_stop enabled=0" )',
            text,
        )
        self.assertEqual(text.count("printl("), 2)

    def test_init_has_no_auto_trigger(self):
        text = ENTRY.read_text(encoding="utf-8")
        match = re.search(
            r"void function PP_Observation_Init\(\)\s*\{(.*?)\}",
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        body = match.group(1)
        code_only = "\n".join(
            line.split("//", 1)[0] for line in body.splitlines()
        ).strip()
        self.assertEqual(code_only, "")
        self.assertNotIn("PP_Clock_", body)

    def test_entry_forbids_sampling_input_and_file_writes(self):
        text = ENTRY.read_text(encoding="utf-8")
        for forbidden in (
            "thread ", "while ", "wait ",
            "GetOrigin", "GetVelocity", "GetPlayerArray", "IsAlive",
            "GetInputAxis", "SetInput",
            "NS_WriteFile", "NS_WriteJSONFile", "NS_Log",
            "printt", "PP_CLOCK_V1 ",
        ):
            self.assertNotIn(forbidden, text)

    def test_scaffold_is_not_in_game_install(self):
        data = self.load_manifest()
        target = MOD / "mod" / "scripts" / "vscripts" / data["Scripts"][0]["Path"]
        self.assertTrue(target.is_file())
        self.assertFalse(str(MOD).lower().startswith("d:\\steam\\"))


if __name__ == "__main__":
    unittest.main()
