import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from tools import build_clock_probe as builder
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
        self.temp_root = Path(self.tmp.name)
        self.stage_root = self.temp_root / "staging_root"
        override = patch.object(builder, "STAGE_ROOT", self.stage_root)
        override.start()
        self.addCleanup(override.stop)
        self.out = self.stage_root / BATCH

    def source_hashes(self):
        return {
            name: sha256(PACKAGE / name)
            for name in ("mod.json.txt", "pp_clock_probe.gnut.txt")
        }

    def test_default_stage_root_is_ignored_logs_path(self):
        self.assertEqual(
            builder.DEFAULT_STAGE_ROOT,
            builder.ROOT / "logs" / "clock_probe_staging",
        )
        ignore = (builder.ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("logs/*", ignore)
        self.assertEqual(builder.STAGE_ROOT, self.stage_root)

    def test_build_outputs_expected_layout_and_preserves_server_scope(self):
        before = self.source_hashes()
        result = build(BATCH)
        self.assertEqual(result["version"], "0.0.3")
        self.assertEqual(result["batch"], BATCH)
        self.assertEqual(sorted(result["files"]), ["mod.json", SCRIPT_REL])
        manifest_path = self.out / "mod.json"
        script_path = self.out / SCRIPT_REL
        self.assertTrue(manifest_path.is_file())
        self.assertTrue(script_path.is_file())
        self.assertEqual(result["files"]["mod.json"], sha256(manifest_path))
        self.assertEqual(result["files"][SCRIPT_REL], sha256(script_path))
        source_manifest = json.loads(
            (PACKAGE / "mod.json.txt").read_text(encoding="utf-8")
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in ("Name", "Version", "LoadPriority", "ConCommands", "Scripts"):
            self.assertEqual(manifest[key], source_manifest[key])
        self.assertEqual(manifest["Scripts"][0]["RunOn"], "SERVER && MP")
        self.assertEqual(
            manifest["Scripts"][0]["ServerCallback"],
            {"After": "PP_Observation_Init", "Destroy": "PP_Clock_Destroy"},
        )
        self.assertTrue(
            all(c["Context"] == "SERVER" for c in manifest["ConCommands"])
        )
        self.assertTrue(manifest["Description"].endswith("not deployed)."))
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
        self.assertIn(
            'const string PP_CLOCK_BATCH = "' + BATCH + '"', script_text
        )
        self.assertEqual(before, self.source_hashes())
        self.assertEqual(
            sorted(p.name for p in self.stage_root.iterdir()), [BATCH]
        )

    def test_rejects_invalid_batch_and_escape_without_writes(self):
        bad_batches = (
            "",
            "0123456789ABCDEF0123456789abcdef",
            "0123456789abcdef0123456789abcde",
            "0123456789abcdef0123456789abcdef0",
            "g123456789abcdef0123456789abcdef",
            PLACEHOLDER,
            "0123456789abcdef0123456789abcde\n",
            "../" + "0" * 32,
            "a/" + "0" * 32,
            "C:\\mock_game\\R2Northstar\\mods\\probe",
            None,
            123,
        )
        external = self.temp_root / "mock_game" / "R2Northstar" / "mods" / "probe"
        for batch in bad_batches:
            with self.subTest(batch=batch):
                with self.assertRaisesRegex(BuildError, "invalid batch id"):
                    build(batch)
                self.assertFalse(self.stage_root.exists())
        self.assertFalse(external.exists())
        self.assertFalse(self.stage_root.exists())

    def test_refuses_existing_output_and_does_not_overwrite(self):
        self.stage_root.mkdir()
        self.out.mkdir()
        sentinel = self.out / "mod.json"
        sentinel.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(BuildError, "already exists"):
            build(BATCH)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
        self.assertFalse((self.out / SCRIPT_REL).exists())

        with tempfile.TemporaryDirectory() as other:
            root2 = Path(other) / "root"
            root2.mkdir()
            file_at_out = root2 / BATCH
            file_at_out.write_text("x", encoding="utf-8")
            with patch.object(builder, "STAGE_ROOT", root2):
                with self.assertRaisesRegex(BuildError, "already exists"):
                    build(BATCH)
            self.assertEqual(file_at_out.read_text(encoding="utf-8"), "x")

    def test_rejects_invalid_or_reparse_stage_root(self):
        self.stage_root.write_text("file", encoding="utf-8")
        with self.assertRaisesRegex(BuildError, "staging root invalid"):
            build(BATCH)
        self.assertEqual(self.stage_root.read_text(encoding="utf-8"), "file")

        self.stage_root.unlink()
        with patch.object(
            builder, "_is_reparse", side_effect=lambda p: Path(p) == self.stage_root
        ):
            with self.assertRaisesRegex(BuildError, "staging root invalid"):
                build(BATCH)
        self.assertFalse(self.stage_root.exists())

        with patch.object(
            builder, "_is_reparse", side_effect=lambda p: Path(p) == self.stage_root.parent
        ):
            with self.assertRaisesRegex(BuildError, "staging root invalid"):
                build(BATCH)
        self.assertFalse(self.stage_root.exists())

    def test_rejects_real_windows_junction_stage_root(self):
        if os.name != "nt":
            self.skipTest("Windows junction unavailable")
        try:
            import _winapi
        except ImportError:
            self.skipTest("Windows junction API unavailable")
        target = self.temp_root / "real_target"
        target.mkdir()
        try:
            _winapi.CreateJunction(str(target), str(self.stage_root))
        except (AttributeError, OSError):
            self.skipTest("Windows junction creation unavailable")
        try:
            with self.assertRaisesRegex(BuildError, "staging root invalid"):
                build(BATCH)
            self.assertEqual(list(target.iterdir()), [])
            self.assertFalse((target / BATCH).exists())
        finally:
            try:
                os.rmdir(self.stage_root)
            except OSError:
                pass

    def test_reparse_detection_uses_windows_attribute(self):
        class Info:
            st_file_attributes = getattr(
                stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
            )

        with patch.object(builder.os, "lstat", return_value=Info()), \
                patch.object(builder.os.path, "islink", return_value=False):
            self.assertTrue(builder._is_reparse("fake"))
        with patch.object(builder.os, "lstat", side_effect=OSError()), \
                patch.object(builder.os.path, "islink", return_value=False):
            self.assertFalse(builder._is_reparse("missing"))

    def test_failed_publish_cleans_only_new_output(self):
        self.stage_root.mkdir()
        sentinel = self.stage_root / "user.txt"
        sentinel.write_text("keep", encoding="utf-8")
        original_open = Path.open

        def failing_open(path_self, *args, **kwargs):
            if path_self.name == "mod.json" and args and args[0] == "xb":
                raise OSError("simulated disk failure")
            return original_open(path_self, *args, **kwargs)

        with patch.object(Path, "open", failing_open):
            with self.assertRaisesRegex(BuildError, "build io error"):
                build(BATCH)
        self.assertFalse(self.out.exists())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
        self.assertEqual(list(self.stage_root.iterdir()), [sentinel])

    def test_malformed_sources_fail_fixed_without_products(self):
        valid_manifest = json.loads(
            (PACKAGE / "mod.json.txt").read_text(encoding="utf-8")
        )
        valid_script = (PACKAGE / "pp_clock_probe.gnut.txt").read_text(
            encoding="utf-8"
        )

        def manifest_bytes(value):
            return json.dumps(value).encode("utf-8")

        altered_runon = json.loads(json.dumps(valid_manifest))
        altered_runon["Scripts"][0]["RunOn"] = "CLIENT && MP"
        altered_callback = json.loads(json.dumps(valid_manifest))
        altered_callback["Scripts"][0]["ServerCallback"]["Destroy"] = "Other"
        altered_command = json.loads(json.dumps(valid_manifest))
        altered_command["ConCommands"][0]["Context"] = "CLIENT"
        surrogate = json.loads(json.dumps(valid_manifest))
        surrogate["Description2"] = "\ud800"
        cases = (
            ("manifest_list", b"[]", valid_script.encode("utf-8"),
             "candidate manifest invalid"),
            ("script_null", b'{"Version":"0.0.3","Scripts":[null]}',
             valid_script.encode("utf-8"), "candidate manifest invalid"),
            ("manifest_utf8", b"\xff\xfe\x00",
             valid_script.encode("utf-8"), "source package unavailable"),
            ("script_utf8", manifest_bytes(valid_manifest), b"\xff\xfe\x00",
             "source package unavailable"),
            ("runon_scope", manifest_bytes(altered_runon),
             valid_script.encode("utf-8"), "candidate manifest invalid"),
            ("callback", manifest_bytes(altered_callback),
             valid_script.encode("utf-8"), "candidate manifest invalid"),
            ("command_scope", manifest_bytes(altered_command),
             valid_script.encode("utf-8"), "candidate manifest invalid"),
            ("surrogate", manifest_bytes(surrogate),
             valid_script.encode("utf-8"), "candidate manifest invalid"),
            ("no_placeholder", manifest_bytes(valid_manifest),
             valid_script.replace(PLACEHOLDER, "x" * 32).encode("utf-8"),
             "candidate placeholder invalid"),
        )
        for name, manifest_data, script_data, expected in cases:
            with self.subTest(name=name):
                pkg = self.temp_root / ("pkg_" + name)
                pkg.mkdir()
                (pkg / "mod.json.txt").write_bytes(manifest_data)
                (pkg / "pp_clock_probe.gnut.txt").write_bytes(script_data)
                with patch.object(builder, "PACKAGE", pkg):
                    with self.assertRaisesRegex(BuildError, expected):
                        build(BATCH)
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = main(["--batch", BATCH])
                    self.assertEqual(code, 2)
                    text = output.getvalue().strip()
                    self.assertEqual(text, expected)
                    self.assertNotIn("Traceback", text)
                    self.assertNotIn(str(pkg), text)
                    self.assertNotIn("Version", text)
                    self.assertNotIn("Description2", text)
                    self.assertNotIn("\ud800", text)
                self.assertFalse(self.stage_root.exists())
                self.assertFalse(self.out.exists())

    def test_valid_unicode_manifest_builds(self):
        manifest_data = json.loads(
            (PACKAGE / "mod.json.txt").read_text(encoding="utf-8")
        )
        manifest_data["Description2"] = "合法 Unicode 😀"
        script_text = (PACKAGE / "pp_clock_probe.gnut.txt").read_text(
            encoding="utf-8"
        )
        pkg = self.temp_root / "pkg_unicode"
        pkg.mkdir()
        (pkg / "mod.json.txt").write_text(
            json.dumps(manifest_data, ensure_ascii=False),
            encoding="utf-8",
        )
        (pkg / "pp_clock_probe.gnut.txt").write_text(
            script_text, encoding="utf-8"
        )
        with patch.object(builder, "PACKAGE", pkg):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["--batch", BATCH])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["batch"], BATCH)
        built_manifest = json.loads(
            (self.out / "mod.json").read_text(encoding="utf-8")
        )
        self.assertEqual(built_manifest["Description2"], "合法 Unicode 😀")
        self.assertEqual(built_manifest["Scripts"][0]["RunOn"], "SERVER && MP")
        self.assertEqual(
            self.out.joinpath("mod.json").read_bytes(),
            json.dumps(
                {**built_manifest}, ensure_ascii=False, indent=2
            ).encode("utf-8") + b"\n",
        )

    def test_cli_rejects_out_option_and_external_path(self):
        external = self.temp_root / "mock_game" / "R2Northstar" / "mods" / "probe"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr), \
                patch("sys.argv", ["build_clock_probe.py"]):
            with self.assertRaises(SystemExit) as context:
                main(["--batch", BATCH, "--out", str(external)])
        self.assertEqual(context.exception.code, 2)
        self.assertFalse(external.exists())
        self.assertFalse(external.parent.exists())
        self.assertFalse(self.stage_root.exists())

    def test_cli_success_and_repeat_refused(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["--batch", BATCH])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["batch"], BATCH)
        self.assertTrue((self.out / "mod.json").is_file())
        before = {
            str(p.relative_to(self.out)): sha256(p)
            for p in self.out.rglob("*") if p.is_file()
        }
        second = io.StringIO()
        with contextlib.redirect_stdout(second):
            code = main(["--batch", BATCH])
        self.assertEqual(code, 2)
        self.assertEqual(second.getvalue().strip(), "output path already exists")
        after = {
            str(p.relative_to(self.out)): sha256(p)
            for p in self.out.rglob("*") if p.is_file()
        }
        self.assertEqual(before, after)
        self.assertFalse(external_exists(self.temp_root, "mock_game"))


def external_exists(root, name):
    return (Path(root) / name).exists()


if __name__ == "__main__":
    unittest.main()
