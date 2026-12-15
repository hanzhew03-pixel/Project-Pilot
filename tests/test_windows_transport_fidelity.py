"""Offline Windows transport fidelity checks for long synthetic text data."""
import base64
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_DOC = ROOT / "docs" / "firewall_v2_integration_candidate.md"
MAIN_SHA256 = "f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5"
POWERSHELL = shutil.which("powershell")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
COMMAND_LINE_LIMIT = 32767
MAIN_UTF16_UNITS = 16900
EXPECTED_PS_EXE = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
PS51 = (
    os.name == "nt" and POWERSHELL is not None
    and Path(POWERSHELL).name.lower() == "powershell.exe"
)

PY_STDIN_RECEIVER = (
    "import hashlib, sys\n"
    "data = sys.stdin.buffer.read()\n"
    "print('LEN=' + str(len(data)))\n"
    "print('SHA=' + hashlib.sha256(data).hexdigest())\n"
    "sys.stdout.flush()\n"
)

PS_STDIN_RECEIVER = r"""
$ErrorActionPreference = 'Stop'
$stream = [Console]::OpenStandardInput()
$buffer = New-Object byte[] 65536
$ms = New-Object System.IO.MemoryStream
while (($n = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
    $ms.Write($buffer, 0, $n)
}
$bytes = $ms.ToArray()
$sha = [System.Security.Cryptography.SHA256]::Create()
$hash = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
Write-Output ("LEN=" + $bytes.Length)
Write-Output ("SHA=" + $hash)
"""

PY_ARG_RECEIVER = (
    "import hashlib, sys\n"
    "arg = sys.argv[1] if len(sys.argv) > 1 else ''\n"
    "data = arg.encode('utf-8')\n"
    "print('ARGC=' + str(max(0, len(sys.argv) - 1)))\n"
    "print('LEN=' + str(len(data)))\n"
    "print('SHA=' + hashlib.sha256(data).hexdigest())\n"
    "sys.stdout.flush()\n"
)

PY_FAIL_RECEIVER = (
    "import hashlib, sys\n"
    "data = sys.stdin.buffer.read()\n"
    "print('LEN=' + str(len(data)))\n"
    "print('SHA=' + hashlib.sha256(data).hexdigest())\n"
    "sys.stdout.flush()\n"
    "raise SystemExit(3)\n"
)

PY_SLEEP_RECEIVER = "import time\ntime.sleep(5)\n"

PY_DUPLICATE_RECEIVER = (
    "print('ARGC=1')\n"
    "print('LEN=5')\n"
    "print('LEN=5')\n"
    "print('SHA=' + '0' * 64)\n"
)

PY_NONZERO_RECEIVER = (
    "import sys\n"
    "print('ARGC=1')\n"
    "print('LEN=5')\n"
    "print('SHA=' + '0' * 64)\n"
    "sys.stdout.flush()\n"
    "raise SystemExit(3)\n"
)

PY_STDERR_RECEIVER = (
    "import sys\n"
    "print('ARGC=1')\n"
    "print('LEN=5')\n"
    "print('SHA=' + '0' * 64)\n"
    "sys.stdout.flush()\n"
    "sys.stderr.write('receiver stderr\\n')\n"
    "sys.stderr.flush()\n"
)

OLD_ARG_HELPER_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:PP_DATA_B64))
$recArg = '"' + $env:PP_REC + '"'
$p = Start-Process -FilePath $env:PP_PY -ArgumentList @($recArg, $data) -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $env:PP_OUT -RedirectStandardError $env:PP_ERR
[System.IO.File]::WriteAllText($env:PP_CHILD_EXIT, [string]$p.ExitCode)
"""

OLD_ARG_LAUNCH_FAULT_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$badExe = Join-Path (Split-Path -Parent $env:PP_REC) 'missing-tool.exe'
$p = Start-Process -FilePath $badExe -ArgumentList @('x') -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $env:PP_OUT -RedirectStandardError $env:PP_ERR
Write-Output ("CHILD_EXIT=" + $p.ExitCode)
"""


def synthetic_payload(utf16_units=MAIN_UTF16_UNITS):
    prefix = (
        'SYNTH|"dq"|\'sq\'|sp ace|\u4e2d\u6587|\U0001F600|\\bs|'
        "lf\n|crlf\r\n|"
    )
    units = len(prefix.encode("utf-16-le")) // 2
    if units > utf16_units:
        raise ValueError("target too small")
    payload = prefix + "A" * (utf16_units - units)
    if len(payload.encode("utf-16-le")) // 2 != utf16_units:
        raise AssertionError("synthetic payload unit mismatch")
    return payload


def parse_stdin_receiver_output(stdout_bytes):
    try:
        lines = stdout_bytes.decode("ascii").replace("\r\n", "\n").splitlines()
        if len(lines) != 2:
            return None
        if not lines[0].startswith("LEN=") or not lines[1].startswith("SHA="):
            return None
        length = int(lines[0][4:])
        digest = lines[1][4:]
        if length < 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
            return None
        return length, digest
    except (UnicodeDecodeError, ValueError):
        return None


def verify_stdin_transport(command, payload_bytes, expected_length,
                           expected_sha256, timeout=15):
    try:
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
    except (OSError, ValueError):
        return False
    try:
        stdout, stderr = process.communicate(
            input=payload_bytes, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.communicate(timeout=2)
        except Exception:
            pass
        return False
    except Exception:
        try:
            process.kill()
        except Exception:
            pass
        return False
    if process.returncode != 0 or stderr:
        return False
    return parse_stdin_receiver_output(stdout) == (
        expected_length, expected_sha256
    )


def stdin_receivers():
    receivers = [("python", [sys.executable, "-c", PY_STDIN_RECEIVER])]
    if PS51:
        receivers.append((
            "powershell51",
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
             PS_STDIN_RECEIVER],
        ))
    return receivers


def _parse_receiver_exit_code(raw):
    if raw is None:
        return None
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        return None
    if not re.fullmatch(r"-?[0-9]+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _parse_old_receiver_output(stdout_bytes):
    if not isinstance(stdout_bytes, (bytes, bytearray)):
        return None
    try:
        text = stdout_bytes.decode("ascii")
    except UnicodeDecodeError:
        return None
    normalized = text.replace("\r\n", "\n")
    if "\r" in normalized:
        return None
    lines = normalized.removesuffix("\n").split("\n")
    if len(lines) != 3 or any(not line for line in lines):
        return None
    fields = {}
    for line in lines:
        if line.count("=") != 1:
            return None
        key, value = line.split("=", 1)
        if key in fields or key not in ("ARGC", "LEN", "SHA"):
            return None
        fields[key] = value
    if set(fields) != {"ARGC", "LEN", "SHA"}:
        return None
    if not re.fullmatch(r"[0-9]+", fields["ARGC"]):
        return None
    if not re.fullmatch(r"[0-9]+", fields["LEN"]):
        return None
    if not re.fullmatch(r"[0-9a-f]{64}", fields["SHA"]):
        return None
    try:
        return int(fields["ARGC"]), int(fields["LEN"]), fields["SHA"]
    except ValueError:
        return None


def evaluate_old_arg_trial(outer_returncode, outer_stdout, outer_stderr,
                           receiver_returncode, receiver_stdout,
                           receiver_stderr, expected_bytes):
    """Separate trial failure from measured data distortion.

    Outer process results, receiver exit file, and receiver output/error files
    are all checked independently before any data comparison.
    """
    expected_sha = hashlib.sha256(expected_bytes).hexdigest()
    failure = None
    if outer_returncode != 0:
        failure = "outer_nonzero"
    elif outer_stderr:
        failure = "outer_stderr"
    elif outer_stdout:
        failure = "outer_unexpected_output"
    elif isinstance(receiver_returncode, bool) or not isinstance(
            receiver_returncode, int):
        failure = "receiver_exit_missing"
    elif receiver_returncode != 0:
        failure = "receiver_nonzero"
    elif receiver_stderr is None:
        failure = "receiver_stderr_missing"
    elif receiver_stderr:
        failure = "receiver_stderr"
    else:
        parsed = _parse_old_receiver_output(receiver_stdout)
        if parsed is None:
            failure = "receiver_output"
        else:
            argc, length, digest = parsed
            sha_match = digest == expected_sha
            accepted = (
                argc == 1 and length == len(expected_bytes) and sha_match
            )
            return {
                "trial_ok": True,
                "accepted": accepted,
                "failure": None if accepted else "data_mismatch",
                "argc": argc,
                "first_len": length,
                "sha_match": sha_match,
                "expected_utf8_bytes": len(expected_bytes),
            }
    return {
        "trial_ok": False,
        "accepted": False,
        "failure": failure,
        "argc": None,
        "first_len": None,
        "sha_match": False,
        "expected_utf8_bytes": len(expected_bytes),
    }


def run_old_arg_trial(folder, receiver, text, helper_script, timeout=60):
    data = text.encode("utf-8")
    out = Path(folder) / "receiver_out.txt"
    err = Path(folder) / "receiver_err.txt"
    child_exit = Path(folder) / "receiver_exit.txt"
    for path in (out, err, child_exit):
        if path.exists():
            path.unlink()
    env = {
        **os.environ,
        "PP_PY": sys.executable,
        "PP_REC": str(receiver),
        "PP_OUT": str(out),
        "PP_ERR": str(err),
        "PP_CHILD_EXIT": str(child_exit),
        "PP_DATA_B64": base64.b64encode(data).decode("ascii"),
    }
    base = {
        "expected_utf16_units": len(text.encode("utf-16-le")) // 2,
        "expected_utf8_bytes": len(data),
    }
    try:
        outer = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
             helper_script],
            capture_output=True, timeout=timeout, env=env,
            creationflags=CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return {**base, "trial_ok": False, "accepted": False,
                "failure": "timeout", "argc": None, "first_len": None,
                "sha_match": False}
    except (OSError, subprocess.SubprocessError):
        return {**base, "trial_ok": False, "accepted": False,
                "failure": "launch_error", "argc": None, "first_len": None,
                "sha_match": False}
    receiver_stdout = out.read_bytes() if out.exists() else b""
    receiver_stderr = err.read_bytes() if err.exists() else None
    exit_bytes = child_exit.read_bytes() if child_exit.exists() else None
    exit_code = _parse_receiver_exit_code(exit_bytes)
    result = evaluate_old_arg_trial(
        outer.returncode, outer.stdout, outer.stderr,
        exit_code, receiver_stdout, receiver_stderr, data,
    )
    result["expected_utf16_units"] = len(text.encode("utf-16-le")) // 2
    return result


class TransportMetricsTests(unittest.TestCase):
    def test_locked_main_static_metrics_and_old_launch_budget(self):
        raw = CANDIDATE_DOC.read_bytes().replace(b"\r\n", b"\n")
        blocks = re.findall(
            rb"```powershell\r?\n(.*?)\r?\n```", raw, re.S
        )
        self.assertEqual(len(blocks), 3)
        main = blocks[1].decode("utf-8").strip()
        self.assertEqual(
            hashlib.sha256(main.encode("utf-8")).hexdigest(), MAIN_SHA256
        )
        self.assertEqual(len(main), 16900)
        self.assertEqual(len(main.encode("utf-16-le")) // 2, MAIN_UTF16_UNITS)
        self.assertEqual(len(main.encode("utf-8")), 16900)
        self.assertEqual(main.count("\n"), 384)
        self.assertEqual(main.count("\r\n"), 0)
        self.assertEqual(main.count('"'), 14)
        self.assertEqual(main.count("'"), 358)
        self.assertEqual(main.count("\\"), 7)
        self.assertEqual(sum(1 for ch in main if ord(ch) > 127), 0)
        self.assertEqual(sum(1 for ch in main if ord(ch) > 0xFFFF), 0)
        self.assertEqual(main.count("\x00"), 0)

        # Count fixed overhead separately. Never construct a launch string.
        wrapper_units = len("& {\n") + len("\n} -AttemptId '") + 32 + 1
        self.assertEqual(wrapper_units, 52)
        options_units = sum(len(flag) + 1 for flag in (
            "-NoProfile", "-NonInteractive", "-Command"
        ))
        argument_units = MAIN_UTF16_UNITS + wrapper_units + options_units
        self.assertEqual(argument_units, 16988)
        exe_units = len(EXPECTED_PS_EXE.encode("utf-16-le")) // 2
        self.assertEqual(exe_units, 57)
        total_units = exe_units + 1 + argument_units + 1  # separator + NUL
        self.assertEqual(total_units, 17047)
        self.assertEqual(COMMAND_LINE_LIMIT - total_units, 15720)

    def test_synthetic_equal_length_and_overlong_binary_stdin(self):
        payload = synthetic_payload(MAIN_UTF16_UNITS)
        self.assertEqual(len(payload.encode("utf-16-le")) // 2, MAIN_UTF16_UNITS)
        self.assertIn('"', payload)
        self.assertIn("'", payload)
        self.assertIn(" ", payload)
        self.assertIn("\u4e2d\u6587", payload)
        self.assertIn("\U0001F600", payload)
        self.assertIn("\\", payload)
        self.assertIn("\n", payload)
        self.assertIn("\r\n", payload)
        data = payload.encode("utf-8")
        self.assertEqual(len(data), 16906)  # UTF-8 bytes, not UTF-16 units
        expected = (len(data), hashlib.sha256(data).hexdigest())
        for name, command in stdin_receivers():
            with self.subTest(receiver=name, size="equal"):
                self.assertTrue(verify_stdin_transport(
                    command, data, expected[0], expected[1]
                ))
            with self.subTest(receiver=name, size="overlong"):
                large_text = synthetic_payload(40000)
                self.assertGreater(
                    len(large_text.encode("utf-16-le")) // 2,
                    COMMAND_LINE_LIMIT,
                )
                large = large_text.encode("utf-8")
                self.assertTrue(verify_stdin_transport(
                    command, large, len(large),
                    hashlib.sha256(large).hexdigest(),
                ))

    def test_binary_stdin_rejects_mismatch_failure_and_timeout(self):
        payload = synthetic_payload(MAIN_UTF16_UNITS)
        data = payload.encode("utf-8")
        digest = hashlib.sha256(data).hexdigest()
        for name, command in stdin_receivers():
            with self.subTest(receiver=name, case="truncated"):
                self.assertFalse(verify_stdin_transport(
                    command, data[:-1], len(data), digest
                ))
            with self.subTest(receiver=name, case="overlong_expected_locked"):
                self.assertFalse(verify_stdin_transport(
                    command, data + b"X", len(data), digest
                ))
            with self.subTest(receiver=name, case="wrong_digest"):
                wrong = ("0" if digest[0] != "0" else "1") + digest[1:]
                self.assertFalse(verify_stdin_transport(
                    command, data, len(data), wrong
                ))
        fail_command = [sys.executable, "-c", PY_FAIL_RECEIVER]
        self.assertFalse(verify_stdin_transport(
            fail_command, data, len(data), digest
        ))
        sleep_command = [sys.executable, "-c", PY_SLEEP_RECEIVER]
        started = time.monotonic()
        self.assertFalse(verify_stdin_transport(
            sleep_command, b"x", 1,
            hashlib.sha256(b"x").hexdigest(), timeout=0.2,
        ))
        self.assertLess(time.monotonic() - started, 4.0)


class TrialEvidenceTests(unittest.TestCase):
    def test_missing_stderr_file_invalidates_both_outcomes(self):
        def simulate(command, *, env, **kwargs):
            digest = hashlib.sha256(b"a").hexdigest()
            Path(env["PP_OUT"]).write_bytes(
                f"ARGC=1\nLEN=1\nSHA={digest}\n".encode("ascii")
            )
            Path(env["PP_CHILD_EXIT"]).write_bytes(b"0")
            return subprocess.CompletedProcess(command, 0, b"", b"")

        with tempfile.TemporaryDirectory() as folder, patch.object(
                subprocess, "run", side_effect=simulate):
            for text in ("a", "b"):
                result = run_old_arg_trial(folder, "stub", text, "")
                self.assertFalse(result["trial_ok"])
                self.assertFalse(result["accepted"])
                self.assertEqual(result["failure"], "receiver_stderr_missing")

    def test_old_trial_faults_are_not_distortion_or_acceptance(self):
        expected = b"sample"
        digest = hashlib.sha256(expected).hexdigest()
        valid_receiver = (
            f"ARGC=1\nLEN={len(expected)}\nSHA={digest}\n"
        ).encode("ascii")
        baseline = evaluate_old_arg_trial(
            0, b"", b"", 0, valid_receiver, b"", expected
        )
        self.assertTrue(baseline["trial_ok"])
        self.assertTrue(baseline["accepted"])
        self.assertIsNone(baseline["failure"])
        mismatch = evaluate_old_arg_trial(
            0, b"", b"", 0,
            f"ARGC=1\nLEN=5\nSHA={digest}\n".encode("ascii"),
            b"", expected,
        )
        self.assertTrue(mismatch["trial_ok"])
        self.assertFalse(mismatch["accepted"])
        self.assertEqual(mismatch["failure"], "data_mismatch")
        self.assertTrue(mismatch["sha_match"])

        self.assertEqual(_parse_receiver_exit_code(b"0"), 0)
        self.assertEqual(_parse_receiver_exit_code(b"-1"), -1)
        for raw in (None, b"", b"0\n", b" 0", b"+0", b"0x3", b"abc",
                    b"0\n3", b"\xff"):
            self.assertIsNone(_parse_receiver_exit_code(raw), raw)

        cases = (
            ("outer_nonzero", dict(outer_returncode=1)),
            ("outer_stderr", dict(outer_stderr=b"err")),
            ("outer_unexpected_output", dict(outer_stdout=b"noise\n")),
            ("receiver_exit_missing", dict(receiver_returncode=None)),
            ("receiver_exit_bool", dict(receiver_returncode=False)),
            ("receiver_nonzero", dict(receiver_returncode=3)),
            ("receiver_stderr", dict(receiver_stderr=b"err")),
            ("bad_separator", dict(receiver_stdout=valid_receiver.replace(
                b"\n", b"\x0b"))),
            ("empty_result", dict(receiver_stdout=b"")),
            ("duplicate_fields", dict(receiver_stdout=(
                f"ARGC=1\nLEN=4\nLEN=4\nSHA={digest}\n"
            ).encode("ascii"))),
            ("missing_field", dict(receiver_stdout=(
                f"ARGC=1\nLEN=4\n"
            ).encode("ascii"))),
            ("malformed_field", dict(receiver_stdout=(
                f"ARGC=x\nLEN=4\nSHA={digest}\n"
            ).encode("ascii"))),
            ("unknown_field", dict(receiver_stdout=(
                f"ARGC=1\nLEN=4\nSHA={digest}\nEXTRA=1\n"
            ).encode("ascii"))),
            ("str_output", dict(receiver_stdout="not-bytes")),
        )
        for name, override in cases:
            with self.subTest(case=name):
                args = dict(
                    outer_returncode=0, outer_stdout=b"",
                    outer_stderr=b"", receiver_returncode=0,
                    receiver_stdout=valid_receiver, receiver_stderr=b"",
                    expected_bytes=expected,
                )
                args.update(override)
                result = evaluate_old_arg_trial(
                    args["outer_returncode"], args["outer_stdout"],
                    args["outer_stderr"], args["receiver_returncode"],
                    args["receiver_stdout"], args["receiver_stderr"],
                    args["expected_bytes"],
                )
                self.assertFalse(result["trial_ok"])
                self.assertFalse(result["accepted"])
                self.assertNotEqual(result["failure"], "data_mismatch")
                self.assertIsNotNone(result["failure"])


@unittest.skipUnless(PS51, "Windows PowerShell 5.1 unavailable")
class WindowsPowerShellTransportTests(unittest.TestCase):
    def test_powershell_51_version(self):
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
             "$PSVersionTable.PSVersion.ToString()"],
            capture_output=True, text=True, timeout=30,
            creationflags=CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.strip().startswith("5.1."))

    def test_old_startprocess_argument_path_scope(self):
        with tempfile.TemporaryDirectory(prefix="pp transport ") as folder:
            receiver_dir = Path(folder) / "fixed receiver folder"
            receiver_dir.mkdir()
            receiver = receiver_dir / "receiver.py"
            receiver.write_text(PY_ARG_RECEIVER, encoding="utf-8")
            self.assertIn(" ", str(receiver))
            cases = (
                ("plain", "A" * 16900, 16900, 16900, 1, 16900, True, True),
                ("space", "hello world", 11, 11, 2, 5, False, False),
                ("quote", "a\"b'c", 5, 5, 1, 5, False, False),
                ("synthetic", synthetic_payload(MAIN_UTF16_UNITS),
                 16900, 16906, 2, 16, False, False),
            )
            records = []
            for (name, text, units, utf8_bytes, argc, first_len,
                 sha_match, accepted) in cases:
                with self.subTest(case=name):
                    result = run_old_arg_trial(
                        folder, receiver, text, OLD_ARG_HELPER_SCRIPT
                    )
                    self.assertTrue(result["trial_ok"], result["failure"])
                    self.assertEqual(result["expected_utf16_units"], units)
                    self.assertEqual(result["expected_utf8_bytes"], utf8_bytes)
                    self.assertEqual(result["argc"], argc)
                    self.assertEqual(result["first_len"], first_len)
                    self.assertIs(result["sha_match"], sha_match)
                    self.assertIs(result["accepted"], accepted)
                    self.assertEqual(
                        result["failure"],
                        None if accepted else "data_mismatch",
                    )
                    records.append({
                        "case": name,
                        "expected_utf16_units": result["expected_utf16_units"],
                        "expected_utf8_bytes": result["expected_utf8_bytes"],
                        "argc": result["argc"],
                        "first_utf8_bytes": result["first_len"],
                        "sha_match": result["sha_match"],
                    })
            self.assertEqual(records, [
                {"case": "plain", "expected_utf16_units": 16900,
                 "expected_utf8_bytes": 16900, "argc": 1,
                 "first_utf8_bytes": 16900, "sha_match": True},
                {"case": "space", "expected_utf16_units": 11,
                 "expected_utf8_bytes": 11, "argc": 2,
                 "first_utf8_bytes": 5, "sha_match": False},
                {"case": "quote", "expected_utf16_units": 5,
                 "expected_utf8_bytes": 5, "argc": 1,
                 "first_utf8_bytes": 5, "sha_match": False},
                {"case": "synthetic", "expected_utf16_units": 16900,
                 "expected_utf8_bytes": 16906, "argc": 2,
                 "first_utf8_bytes": 16, "sha_match": False},
            ])

    def test_windows_receiver_faults(self):
        with tempfile.TemporaryDirectory(prefix="pp transport fault ") as folder:
            receiver_dir = Path(folder) / "fixed receiver folder"
            receiver_dir.mkdir()
            self.assertIn(" ", str(receiver_dir))
            scripts = (
                ("empty_receiver.py", "raise SystemExit(0)\n",
                 "receiver_output"),
                ("duplicate_receiver.py", PY_DUPLICATE_RECEIVER,
                 "receiver_output"),
                ("nonzero_receiver.py", PY_NONZERO_RECEIVER,
                 "receiver_nonzero"),
                ("stderr_receiver.py", PY_STDERR_RECEIVER,
                 "receiver_stderr"),
            )
            for filename, source, expected_failure in scripts:
                receiver = receiver_dir / filename
                receiver.write_text(source, encoding="utf-8")
                with self.subTest(case=filename):
                    result = run_old_arg_trial(
                        folder, receiver, "hello world",
                        OLD_ARG_HELPER_SCRIPT,
                    )
                    self.assertFalse(result["trial_ok"])
                    self.assertFalse(result["accepted"])
                    self.assertEqual(result["failure"], expected_failure)
                    self.assertNotEqual(result["failure"], "data_mismatch")
                    self.assertEqual(result["expected_utf16_units"], 11)
                    self.assertEqual(result["expected_utf8_bytes"], 11)

            started = time.monotonic()
            timeout_result = run_old_arg_trial(
                folder, receiver_dir / "empty_receiver.py", "hello world",
                "Start-Sleep -Seconds 5\n", timeout=0.2,
            )
            self.assertFalse(timeout_result["trial_ok"])
            self.assertFalse(timeout_result["accepted"])
            self.assertEqual(timeout_result["failure"], "timeout")
            self.assertNotEqual(timeout_result["failure"], "data_mismatch")
            self.assertLess(time.monotonic() - started, 4.0)

            launch_result = run_old_arg_trial(
                folder, receiver_dir / "empty_receiver.py", "hello world",
                OLD_ARG_LAUNCH_FAULT_SCRIPT, timeout=15,
            )
            self.assertFalse(launch_result["trial_ok"])
            self.assertFalse(launch_result["accepted"])
            self.assertIn(
                launch_result["failure"],
                ("outer_nonzero", "outer_stderr"),
            )
            self.assertNotEqual(launch_result["failure"], "data_mismatch")


if __name__ == "__main__":
    unittest.main()
