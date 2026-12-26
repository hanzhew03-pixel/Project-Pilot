'''In-memory unit tests for probe_batch_cli using fictional data only.'''

import io
import json
import sys
import types
import unittest
from unittest.mock import Mock, patch

from tools import probe_batch_cli as cli


INVALID = 'invalid batch\n'


def row(**changes):
    value = {
        'kind': 'early_unknown',
        'reads': 0,
        'state_code': None,
        'boot_delta_s': None,
        'intro_delta_s': None,
        'intro_bucket': 'missing',
    }
    value.update(changes)
    return value


def line_bytes(value):
    text = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=True,
        separators=(',', ':'),
    )
    return text.encode('utf-8')


def batch_bytes(*rows, newline=b'\n'):
    return b''.join(line_bytes(value) + newline for value in rows)


class TrackingBytesIO:
    def __init__(self, data):
        self._stream = io.BytesIO(data)
        self.reads = []
        self.bytes_read = 0

    def read(self, amount=-1):
        self.reads.append(amount)
        data = self._stream.read(amount)
        self.bytes_read += len(data)
        return data


class ProbeBatchCliTests(unittest.TestCase):
    def setUp(self):
        self.summarize = Mock(return_value={'count': 0})
        package = types.ModuleType('tools')
        package.__path__ = []
        module = types.ModuleType('tools.probe_batch')
        module.summarize = self.summarize
        module_patch = patch.dict(
            sys.modules,
            {'tools': package, 'tools.probe_batch': module},
        )
        module_patch.start()
        self.addCleanup(module_patch.stop)

    def invoke(self, payload=b'', argv=()):
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = cli.main(list(argv), io.BytesIO(payload), stdout, stderr)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_invalid(self, payload):
        self.summarize.reset_mock()
        code, stdout, stderr = self.invoke(payload)
        self.assertEqual((code, stdout, stderr), (2, '', INVALID))
        self.summarize.assert_not_called()

    def test_empty_stream_is_valid(self):
        code, stdout, stderr = self.invoke()
        self.assertEqual((code, stdout, stderr), (0, '{"count":0}\n', ''))
        self.summarize.assert_called_once_with([])

    def test_valid_jsonl_and_stable_json_output(self):
        first = row()
        second = row(
            kind='has_reads',
            reads=2,
            state_code=None,
            boot_delta_s=4,
            intro_delta_s=-1,
            intro_bucket='negative',
        )
        self.summarize.return_value = {'z': 0, 'a': {'y': 2, 'x': 1}}

        code, stdout, stderr = self.invoke(batch_bytes(first, second))

        expected = json.dumps(
            {'z': 0, 'a': {'y': 2, 'x': 1}},
            sort_keys=True,
            separators=(',', ':'),
        ) + '\n'
        self.assertEqual((code, stdout, stderr), (0, expected, ''))
        self.assertEqual(self.summarize.call_args.args[0], [first, second])

    def test_crlf_all_kinds_and_numeric_bounds_are_valid(self):
        rows = [
            row(state_code=-2147483648, boot_delta_s=0),
            row(
                kind='later_unknown',
                reads=7,
                state_code=2147483647,
                intro_delta_s=-172799,
                intro_bucket='negative',
            ),
            row(
                kind='has_reads',
                reads=1,
                state_code=None,
                boot_delta_s=12,
                intro_delta_s=0,
                intro_bucket='zero',
            ),
            row(
                kind='other_empty',
                reads=0,
                state_code=None,
                boot_delta_s=172799,
                intro_delta_s=None,
                intro_bucket='missing',
            ),
        ]
        code, stdout, stderr = self.invoke(batch_bytes(*rows, newline=b'\r\n'))
        self.assertEqual((code, stdout, stderr), (0, '{"count":0}\n', ''))
        self.assertEqual(self.summarize.call_args.args[0], rows)

    def test_schema_violations_are_rejected(self):
        bad_rows = [
            row(secret='fictional-private-sentinel'),
            {key: value for key, value in row().items() if key != 'kind'},
            row(kind='unknown'),
            row(reads=-1),
            row(reads=True),
            row(reads=1),
            row(kind='other_empty', reads=1),
            row(kind='has_reads', reads=0),
            row(kind='has_reads', reads=1, state_code=3),
            row(kind='other_empty', state_code=0),
            row(state_code=2147483648),
            row(state_code=-2147483649),
            row(state_code=True),
            row(boot_delta_s=-1),
            row(boot_delta_s=172800),
            row(boot_delta_s=False),
            row(intro_delta_s=-172800),
            row(intro_delta_s=172800),
            row(intro_delta_s=True),
            row(intro_bucket='zero'),
            row(boot_delta_s=100, intro_delta_s=172700, intro_bucket='positive'),
        ]
        for bad_row in bad_rows:
            with self.subTest(bad_row=bad_row):
                self.assert_invalid(batch_bytes(bad_row))

    def test_json_format_errors_are_rejected(self):
        valid = line_bytes(row())
        invalid_payloads = [
            b'\n',
            b' \r\n',
            b'[]\n',
            b'null\n',
            b'{}\n',
            valid,
            valid + b'\n\n',
            b'\xef\xbb\xbf' + valid + b'\n',
            b'{}\r{}\n',
            b'{\xff}\n',
            b'{not-json}\n',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                self.assert_invalid(payload)

    def test_duplicate_object_keys_are_rejected(self):
        body = line_bytes(row()).decode('utf-8')
        duplicate = body.replace('"kind":', '"kind":"later_unknown","kind":', 1)
        escaped_duplicate = duplicate.replace('"kind"', '"\\u006bind"', 1)
        self.assert_invalid(duplicate.encode('utf-8') + b'\n')
        self.assert_invalid(escaped_duplicate.encode('utf-8') + b'\n')

    def test_non_finite_numbers_are_rejected(self):
        payloads = [
            b'{"kind":"early_unknown","reads":0,"state_code":null,"boot_delta_s":NaN,"intro_delta_s":null,"intro_bucket":"missing"}\n',
            b'{"kind":"early_unknown","reads":0,"state_code":null,"boot_delta_s":null,"intro_delta_s":Infinity,"intro_bucket":"missing"}\n',
            b'{"kind":"early_unknown","reads":0,"state_code":null,"boot_delta_s":null,"intro_delta_s":-Infinity,"intro_bucket":"missing"}\n',
            b'{"kind":"early_unknown","reads":0,"state_code":null,"boot_delta_s":null,"intro_delta_s":1e1000,"intro_bucket":"positive"}\n',
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                self.assert_invalid(payload)

    def test_truncated_and_unterminated_input_is_rejected(self):
        valid = line_bytes(row())
        for payload in (
            valid[:-1] + b'\n',
            valid,
            valid[:-2] + b'\n',
            b'{' + b'x' * 4096,
        ):
            with self.subTest(payload=payload):
                self.assert_invalid(payload)

    def test_line_and_batch_bounds_are_inclusive(self):
        body = line_bytes(row())

        exact_line = b' ' * (4095 - len(body)) + body + b'\n'
        self.assertEqual(len(exact_line), 4096)
        code, stdout, stderr = self.invoke(exact_line)
        self.assertEqual((code, stderr), (0, ''))
        self.assertEqual(stdout, '{"count":0}\n')

        self.summarize.reset_mock()
        overlong_line = b' ' * (4096 - len(body)) + body + b'\n'
        self.assertEqual(len(overlong_line), 4097)
        self.assert_invalid(overlong_line)

        line_256 = b' ' * (255 - len(body)) + body + b'\n'
        self.assertEqual(len(line_256), 256)
        exact_batch = line_256 * 4096
        self.assertEqual(len(exact_batch), 1024 * 1024)
        code, stdout, stderr = self.invoke(exact_batch)
        self.assertEqual((code, stderr), (0, ''))
        self.assertEqual(stdout, '{"count":0}\n')
        self.assertEqual(self.summarize.call_count, 1)

        self.summarize.reset_mock()
        over_line = b' ' * (256 - len(body)) + body + b'\n'
        over_batch = over_line * 4096
        self.assertGreater(len(over_batch), 1024 * 1024)
        self.assert_invalid(over_batch)

        self.assert_invalid(batch_bytes(*([row()] * 4097)))

    def test_reads_remain_bounded_for_oversized_input(self):
        stream = TrackingBytesIO(b'{' + b'a' * (2 * 1024 * 1024))
        stdout = io.StringIO()
        stderr = io.StringIO()

        code = cli.main([], stream, stdout, stderr)

        self.assertEqual((code, stdout.getvalue(), stderr.getvalue()), (2, '', INVALID))
        self.assertLessEqual(stream.bytes_read, 1024 * 1024 + 1)
        self.assertTrue(stream.reads)
        self.assertTrue(all(0 < amount <= 8192 for amount in stream.reads))
        self.summarize.assert_not_called()

    def test_invalid_input_and_exceptions_do_not_leak_data(self):
        secret = 'PRIVATE_SYNTHETIC_SENTINEL'
        code, stdout, stderr = self.invoke(batch_bytes(row(secret=secret)))
        self.assertEqual((code, stdout, stderr), (2, '', INVALID))
        self.assertNotIn(secret, stdout + stderr)

        self.summarize.reset_mock()
        self.summarize.side_effect = RuntimeError(secret)
        code, stdout, stderr = self.invoke(batch_bytes(row()))
        self.assertEqual((code, stdout, stderr), (2, '', INVALID))
        self.assertNotIn(secret, stdout + stderr)
        self.assertNotIn('Traceback', stdout + stderr)

    def test_no_output_before_the_entire_batch_is_valid(self):
        payload = batch_bytes(row()) + b'{"kind":"has_reads"\n'
        code, stdout, stderr = self.invoke(payload)
        self.assertEqual((code, stdout, stderr), (2, '', INVALID))
        self.summarize.assert_not_called()

        output = Mock()
        errors = io.StringIO()
        code = cli.main([], io.BytesIO(payload), output, errors)
        self.assertEqual((code, errors.getvalue()), (2, INVALID))
        output.write.assert_not_called()
        output.flush.assert_not_called()
        self.summarize.assert_not_called()

    def test_output_errors_return_two_without_leaking_details(self):
        payload = batch_bytes(row())
        self.summarize.return_value = {'ok': True}
        output = Mock()
        output.write.return_value = 1
        errors = io.StringIO()

        code = cli.main([], io.BytesIO(payload), output, errors)

        self.assertEqual((code, errors.getvalue()), (2, INVALID))
        output.write.assert_called_once()

        self.summarize.reset_mock()
        output = Mock()
        output.write.side_effect = OSError('PRIVATE_OUTPUT_SENTINEL')
        errors = io.StringIO()
        code = cli.main([], io.BytesIO(payload), output, errors)
        self.assertEqual((code, errors.getvalue()), (2, INVALID))
        self.assertNotIn('PRIVATE_OUTPUT_SENTINEL', errors.getvalue())

    def test_default_streams_and_argument_rejection(self):
        payload = batch_bytes(row())
        stdin = types.SimpleNamespace(buffer=io.BytesIO(payload))
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch.object(sys, 'argv', ['probe_batch_cli.py']):
            with patch.object(sys, 'stdin', stdin):
                with patch.object(sys, 'stdout', stdout):
                    with patch.object(sys, 'stderr', stderr):
                        code = cli.main()
        self.assertEqual((code, stdout.getvalue(), stderr.getvalue()), (0, '{"count":0}\n', ''))

        self.summarize.reset_mock()
        unread = io.BytesIO(payload)
        output = io.StringIO()
        errors = io.StringIO()
        code = cli.main(['--help'], unread, output, errors)
        self.assertEqual((code, output.getvalue(), errors.getvalue()), (2, '', INVALID))
        self.assertEqual(unread.tell(), 0)
        self.summarize.assert_not_called()

    def test_error_reporting_failure_still_returns_two(self):
        output = Mock()
        errors = Mock()
        errors.write.side_effect = OSError('PRIVATE_ERROR_SENTINEL')

        code = cli.main([], io.BytesIO(b'{}\n'), output, errors)

        self.assertEqual(code, 2)
        output.write.assert_not_called()
        errors.write.assert_called_once_with(INVALID)
        self.summarize.assert_not_called()

    def test_invalid_summary_is_rejected_without_output(self):
        for value in ([], {'value': float('nan')}, {'value': float('inf')}):
            with self.subTest(value=value):
                self.summarize.reset_mock()
                self.summarize.return_value = value
                code, stdout, stderr = self.invoke(batch_bytes(row()))
                self.assertEqual((code, stdout, stderr), (2, '', INVALID))
                self.summarize.assert_called_once()


if __name__ == '__main__':
    unittest.main()
