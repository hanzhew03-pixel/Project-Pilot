import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools.build_clock_probe import (
    PACKAGE,
    PLACEHOLDER,
    SCRIPT_REL,
    BuildError,
    build,
    main,
)

BATCH = "0123456789abcdef0123456789abcdef"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ClockProbeBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "stage"

    def source_hashes(self):
        return {
            name: sha256(PACKAGE / name)
            for name in ("mod.json.txt", "pp_clock_probe.gnut.txt")
        }

    def test_build_outputs_expected_layout_and_content(self):
        before = self.source_hashes()
        result = build(BATCH, self.out)
        self.assertEqual(result["version"], "0.0.3")
        self.assertEqual(result["batch"], BATCH)
        self.assertEqual(
            sorted(result["files"]),
            ["mod.json", SCRIPT_REL],
        )
        manifest_path = self.out / "mod.json"
        script_path = self.out / SCRIPT_REL
        self.assertTrue(manifest_path.is_file())
        self.assertTrue(script_path.is_file())
        self.assertEqual(
            result["files"]["mod.json"], sha256(manifest_path)
        )
        self.assertEqual(
            result["files"][SCRIPT_REL], sha256(script_path)
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["Version"], "0.0.3")
        self.assertEqual(
            manifest["Description"],
            "Project Pilot clock probe 0.0.3 (offline staged; not deployed).",
        )
        self.assertNotIn("placeholder", manifest["Description"].lower())
        source = (PACKAGE / "pp_clock_probe.gnut.txt").read_text(
            encoding="utf-8"
        )
        self.assertEqual(
            script_path.read_text(encoding="utf-8"),
            source.replace(PLACEHOLDER, BATCH),
        )
        script_text = script_path.read_text(encoding="utf-8")
        self.assertNotIn(PLACEHOLDER, script_text)
        self.assertNotIn('"draft_only"', script_text)
        self.assertIn('const string PP_CLOCK_BATCH = "' + BATCH + '"', script_text)
        self.assertEqual(before, self.source_hashes())

    def test_rejects_invalid_batch_without_creating_output(self):
        for batch in (
            "",
            "0123456789ABCDEF0123456789abcdef",
            "0123456789abcdef0123456789abcde",
            "0123456789abcdef0123456789abcdef0",
            "g123456789abcdef0123456789abcdef",
            PLACEHOLDER,
            "0123456789abcdef0123456789abcde\n",
            None,
            123,
        ):
            with self.subTest(batch=batch):
                with self.assertRaisesRegex(BuildError, "invalid batch id"):
                    build(batch, self.out)
                self.assertFalse(self.out.exists())

    def test_refuses_existing_output_and_does_not_overwrite(self):
        self.out.mkdir()
        sentinel = self.out / "mod.json"
        sentinel.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(BuildError, "already exists"):
            build(BATCH, self.out)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
        self.assertFalse((self.out / SCRIPT_REL).exists())

        file_out = Path(self.tmp.name) / "file"
        file_out.write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(BuildError, "already exists"):
            build(BATCH, file_out)
        self.assertEqual(file_out.read_text(encoding="utf-8"), "x")

    def test_refuses_output_inside_source_package(self):
        with self.assertRaisesRegex(BuildError, "inside source package"):
            build(BATCH, PACKAGE / "stage")
        self.assertFalse((PACKAGE / "stage").exists())

    def test_cli_success_and_errors(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["--batch", BATCH, "--out", str(self.out)])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["batch"], BATCH)
        self.assertTrue((self.out / "mod.json").is_file())

        bad = io.StringIO()
        second = Path(self.tmp.name) / "second"
        with contextlib.redirect_stdout(bad):
            code = main(["--batch", "bad", "--out", str(second)])
        self.assertEqual(code, 2)
        self.assertEqual(bad.getvalue().strip(), "invalid batch id")
        self.assertFalse(second.exists())


if __name__ == "__main__":
    unittest.main()
