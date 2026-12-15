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
        with tempfile.TemporaryDirectory(prefix="pp_transport_") as folder:
            receiver = Path(folder) / "receiver.py"
            receiver.write_text(PY_ARG_RECEIVER, encoding="utf-8")
            helper = r"""
$ErrorActionPreference = 'Stop'
$data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:PP_DATA_B64))
$out = $env:PP_OUT
$err = $env:PP_ERR
$p = Start-Process -FilePath $env:PP_PY -ArgumentList @($env:PP_REC, $data) -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $out -RedirectStandardError $err
Write-Output ("EXIT=" + $p.ExitCode)
"""

            def run_old(text):
                data = text.encode("utf-8")
                out = Path(folder) / "out.txt"
                err = Path(folder) / "err.txt"
                for path in (out, err):
                    if path.exists():
                        path.unlink()
                env = {
                    **os.environ,
                    "PP_PY": sys.executable,
                    "PP_REC": str(receiver),
                    "PP_OUT": str(out),
                    "PP_ERR": str(err),
                    "PP_DATA_B64": base64.b64encode(data).decode("ascii"),
                }
                result = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                     helper],
                    capture_output=True, timeout=60, env=env,
                    creationflags=CREATE_NO_WINDOW,
                )
                if result.returncode != 0 or not out.exists():
                    return {"accepted": False, "argc": None,
                            "length": None, "sha_match": False}
                lines = out.read_bytes().decode("ascii", "replace").splitlines()
                fields = {}
                for line in lines:
                    if "=" in line:
                        key, value = line.split("=", 1)
                        fields[key] = value
                expected_sha = hashlib.sha256(data).hexdigest()
                accepted = (
                    err.exists() and err.read_bytes() == b""
                    and fields.get("ARGC") == "1"
                    and fields.get("LEN") == str(len(data))
                    and fields.get("SHA") == expected_sha
                )
                return {
                    "accepted": accepted,
                    "argc": fields.get("ARGC"),
                    "length": fields.get("LEN"),
                    "sha_match": fields.get("SHA") == expected_sha,
                }

            plain = "A" * 16900
            plain_result = run_old(plain)
            self.assertTrue(plain_result["accepted"])
            space_result = run_old("hello world")
            self.assertFalse(space_result["accepted"])
            self.assertNotEqual(space_result["argc"], "1")
            quote_result = run_old("a\"b'c")
            self.assertFalse(quote_result["accepted"])
            self.assertFalse(quote_result["sha_match"])
            synthetic_result = run_old(synthetic_payload(MAIN_UTF16_UNITS))
            self.assertFalse(synthetic_result["accepted"])


if __name__ == "__main__":
    unittest.main()
