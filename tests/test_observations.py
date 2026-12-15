import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.check_observations import check, main as check_main, validated_span

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "check_observations.py"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def sample(i, **changes):
    row = dict(version=1, session="synthetic", source="server", map="mp_angel_city",
               seq=i, time_s=i / 10, position=[1, 2, 3], velocity=[0, 0, 0],
               grounded=False, wall_running=False, jump_pressed=None, forward=0, right=0)
    return json.dumps({**row, **changes})


class ObservationTests(unittest.TestCase):
    def test_missing_is_distinct_from_zero(self):
        report = check([sample(0), sample(1, grounded=True, forward=None)])
        self.assertEqual(report["missing"], {"jump_pressed": 2, "forward": 1})
        self.assertEqual(report["landing_candidates"], 1)
        self.assertEqual(report["duration_s"], 0.1)

    def test_no_inferred_landing_over_unknown(self):
        report = check([sample(0), sample(1, grounded=None), sample(2, grounded=True)])
        self.assertEqual(report["landing_candidates"], 0)

    def test_order_and_isolation(self):
        for change in [dict(seq=2), dict(seq=0), dict(time_s=0), dict(session="other"),
                       dict(source="client"), dict(map="other"), dict(time_s=0.01)]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "第 2 行"):
                check([sample(0, time_s=0.05), sample(1, **change)])

    def test_rejects_invalid_data(self):
        for change in [dict(forward=True), dict(time_s=float("nan")), dict(grounded=1),
                       dict(position=[1, 2]), dict(velocity=[0, 1, float("inf")]),
                       dict(right="0"), dict(seq=True), dict(version=True), dict(extra=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                check([sample(0), sample(1, **change)])

    def test_invalid_json_and_insufficient_rows(self):
        for rows in [[], [sample(0)], [sample(0), ""], [sample(0), "{"],
                     [sample(0), '{"seq":1,' + sample(1)[1:]]]:
            with self.assertRaises(ValueError):
                check(rows)

    def test_unreliable_interval_and_span_rejected(self):
        lines = [
            sample(0, time_s=9007199254740992.0),
            sample(1, time_s=9007199254740993),
        ]
        with self.assertRaisesRegex(ValueError, "时间间隔无法可靠表示"):
            check(lines)
        with self.assertRaisesRegex(ValueError, "时间跨度无法可靠表示"):
            validated_span(
                {"time_s": 9007199254740992.0},
                {"time_s": 9007199254740993},
            )

    def test_large_integer_interval_is_representable(self):
        report = check([
            sample(0, time_s=9007199254740992),
            sample(1, time_s=9007199254740994),
        ])
        self.assertEqual(report["duration_s"], 2)

    def test_mixed_precision_unrepresentable_positive_interval_rejected(self):
        lines = [
            sample(0, time_s=9007199254740992.0),
            sample(1, time_s=9007199254740995),
        ]
        with self.assertRaisesRegex(ValueError, "时间间隔无法可靠表示"):
            check(lines)
        with self.assertRaisesRegex(ValueError, "时间跨度无法可靠表示"):
            validated_span(
                {"time_s": 9007199254740992.0},
                {"time_s": 9007199254740995},
            )

    def test_exact_mixed_precision_interval_allowed(self):
        report = check([
            sample(0, time_s=9007199254740992.0),
            sample(1, time_s=9007199254740994),
        ])
        self.assertEqual(report["duration_s"], 2.0)

    def test_constraints_negative_missing_and_type_boundaries(self):
        cases = (
            dict(seq=-1),
            dict(seq=1.0),
            dict(time_s=-0.1),
            dict(time_s=True),
            dict(time_s="0.2"),
            dict(version=2),
            dict(version=1.0),
            dict(version="1"),
            dict(session=""),
            dict(session="   "),
            dict(session=123),
            dict(map="other"),
            dict(map=123),
            dict(source="Server"),
            dict(position="123"),
            dict(position=[1, 2, True]),
            dict(position=[1, 2, 3, 4]),
            dict(velocity=[0, None, 0]),
            dict(grounded="false"),
            dict(forward=False),
            dict(right="0"),
        )
        for change in cases:
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "第 2 行：格式或字段值无效"):
                    check([sample(0), sample(1, **change)])

    def test_duplicate_json_keys_rejected(self):
        row = json.loads(sample(1))
        text = json.dumps(row)
        duplicate = text[:-1] + ',"seq":1}'
        with self.assertRaisesRegex(ValueError, "第 2 行：格式或字段值无效"):
            check([sample(0), duplicate])
        row = json.loads(sample(0))
        duplicated = json.dumps(row)[:-1] + ',"source":"client"}'
        with self.assertRaisesRegex(ValueError, "第 1 行：格式或字段值无效"):
            check([duplicated, sample(1)])

    def test_cli_directory_path_unreadable(self):
        with tempfile.TemporaryDirectory() as folder:
            output = io.StringIO()
            with patch("sys.argv", ["check_observations.py", folder]), \
                    contextlib.redirect_stdout(output):
                code = check_main()
            self.assertEqual(code, 2)
            self.assertEqual(output.getvalue().strip(), "无法读取 UTF-8 文件")

    def run_cli_process(self, *args):
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
            creationflags=CREATE_NO_WINDOW,
        )

    def test_process_cli_parameter_errors_are_fixed_and_private(self):
        with tempfile.TemporaryDirectory() as folder:
            valid = Path(folder) / "a.jsonl"
            valid.write_text(
                sample(0) + "\n" + sample(1) + "\n", encoding="utf-8"
            )
            cases = (
                ("extra_path", [str(valid), "private-demo/b.jsonl"],
                 ("private-demo", "b.jsonl", str(valid), folder)),
                ("unknown_option_private", [
                    "--private-demo-secret=private-value-123", str(valid)
                ], ("private-demo", "private-value-123")),
                ("unknown_option_pair", [
                    "--secret", "private-demo/value", str(valid)
                ], ("secret", "private-demo", "value")),
                ("missing_argument", [], ()),
            )
            for name, args, forbidden in cases:
                with self.subTest(name=name):
                    result = self.run_cli_process(*args)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr.strip(), "命令参数无效")
                    combined = result.stdout + result.stderr
                    self.assertNotIn("Traceback", combined)
                    self.assertNotIn("usage:", combined.lower())
                    for value in forbidden:
                        self.assertNotIn(value, combined)

    def test_process_cli_help_and_existing_error_classes(self):
        with tempfile.TemporaryDirectory() as folder:
            valid = Path(folder) / "valid.jsonl"
            valid.write_text(
                sample(0) + "\n" + sample(1) + "\n", encoding="utf-8"
            )
            invalid = Path(folder) / "invalid.jsonl"
            invalid.write_text(sample(0) + "\n", encoding="utf-8")
            missing = str(Path(folder) / "private-demo" / "missing.jsonl")

            help_result = self.run_cli_process("--help")
            self.assertEqual(help_result.returncode, 0)
            self.assertIn("usage:", help_result.stdout.lower())
            self.assertIn("check_observations.py", help_result.stdout)
            self.assertEqual(help_result.stderr, "")

            ok = self.run_cli_process(str(valid))
            self.assertEqual(ok.returncode, 0)
            self.assertEqual(ok.stderr, "")
            summary = json.loads(ok.stdout.strip())
            self.assertEqual(summary["samples"], 2)
            self.assertNotIn("synthetic", ok.stdout)

            data_error = self.run_cli_process(str(invalid))
            self.assertEqual(data_error.returncode, 1)
            self.assertEqual(data_error.stdout.strip(), "至少需要两条样本")
            self.assertEqual(data_error.stderr, "")
            self.assertNotIn("Traceback", data_error.stdout + data_error.stderr)
            self.assertNotIn(str(invalid), data_error.stdout + data_error.stderr)

            read_error = self.run_cli_process(missing)
            self.assertEqual(read_error.returncode, 2)
            self.assertEqual(read_error.stdout.strip(), "无法读取 UTF-8 文件")
            self.assertEqual(read_error.stderr, "")
            self.assertNotIn("private-demo", read_error.stdout + read_error.stderr)
            self.assertNotIn("missing.jsonl", read_error.stdout + read_error.stderr)

    def run_cli(self, content=None, *, args=None, binary=False):
        with tempfile.TemporaryDirectory() as folder:
            if content is not None:
                path = Path(folder) / "observations.jsonl"
                if binary:
                    path.write_bytes(content)
                else:
                    path.write_text(content, encoding="utf-8")
                argv = ["check_observations.py", str(path)]
            else:
                argv = args
            output = io.StringIO()
            errors = io.StringIO()
            with patch("sys.argv", argv), contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(errors):
                code = check_main()
            return code, output.getvalue()

    def test_cli_valid_bom_crlf_and_summary_only(self):
        content = (
            "\ufeff"
            + sample(0, session="secret-session", position=[9, 8, 7])
            + "\r\n"
            + sample(1, session="secret-session", grounded=True)
            + "\r\n"
        ).encode("utf-8")
        code, output = self.run_cli(content, binary=True)
        self.assertEqual(code, 0)
        summary = json.loads(output.strip())
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["source"], "server")
        self.assertEqual(summary["landing_candidates"], 1)
        self.assertNotIn("secret-session", output)
        self.assertNotIn("[9, 8, 7]", output)

    def test_cli_exit_codes_and_fixed_errors(self):
        cases = (
            ("one_sample", sample(0), False, 1, "至少需要两条样本"),
            (
                "format",
                sample(0) + "\n" + sample(1, session="other") + "\n",
                False,
                1,
                "混入其他会话或采样端",
            ),
            ("invalid_utf8", b"\xff\xfe\x00", True, 2, "无法读取 UTF-8 文件"),
        )
        for name, content, binary, expected, marker in cases:
            with self.subTest(name=name):
                code, output = self.run_cli(content, binary=binary)
                self.assertEqual(code, expected)
                self.assertIn(marker, output)
                self.assertNotIn("other", output)

    def test_cli_missing_file_and_arguments(self):
        code, output = self.run_cli(
            args=["check_observations.py", "missing-file.jsonl"]
        )
        self.assertEqual(code, 2)
        self.assertEqual(output.strip(), "无法读取 UTF-8 文件")
        with self.assertRaises(SystemExit) as context:
            self.run_cli(args=["check_observations.py"])
        self.assertEqual(context.exception.code, 2)
