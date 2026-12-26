'''Bounded command-line interface for anonymous JSONL probe batches.'''

import json
import math
import sys

from tools.probe_diagnostics import _validate_row

MAX_INPUT_BYTES = 1024 * 1024
MAX_LINES = 4096
MAX_LINE_BYTES = 4096
_READ_CHUNK_BYTES = 8192
_ERROR = 'invalid batch\n'


class _InvalidBatch(Exception):
    pass


def _object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _InvalidBatch
        result[key] = value
    return result


def _reject_constant(_value):
    raise _InvalidBatch


def _parse_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise _InvalidBatch
    return value


def _read_bounded(stream):
    chunks = []
    total = 0
    while True:
        remaining = MAX_INPUT_BYTES - total
        amount = min(_READ_CHUNK_BYTES, remaining + 1)
        chunk = stream.read(amount)
        if chunk is None:
            raise _InvalidBatch
        if not isinstance(chunk, (bytes, bytearray, memoryview)):
            raise _InvalidBatch
        if len(chunk) > amount:
            raise _InvalidBatch
        if len(chunk) == 0:
            break
        data = bytes(chunk)
        total += len(data)
        if total > MAX_INPUT_BYTES:
            raise _InvalidBatch
        chunks.append(data)
    return b''.join(chunks)


def _parse_batch(raw):
    if not raw:
        return []
    if not raw.endswith(b'\n'):
        raise _InvalidBatch
    if raw.startswith(b'\xef\xbb\xbf'):
        raise _InvalidBatch

    position = 0
    while True:
        position = raw.find(b'\r', position)
        if position < 0:
            break
        if position + 1 >= len(raw) or raw[position + 1] != 10:
            raise _InvalidBatch
        position += 2

    raw_lines = raw.split(b'\n', MAX_LINES+1)[:-1]
    if len(raw_lines) > MAX_LINES:
        raise _InvalidBatch

    records = []
    for raw_line in raw_lines:
        if len(raw_line) + 1 > MAX_LINE_BYTES:
            raise _InvalidBatch
        if raw_line.endswith(b'\r'):
            raw_line = raw_line[:-1]

        text = raw_line.decode('utf-8', errors='strict')
        if '\ufeff' in text or not text.strip():
            raise _InvalidBatch
        value = json.loads(
            text,
            object_pairs_hook=_object_without_duplicates,
            parse_constant=_reject_constant,
            parse_float=_parse_float,
        )
        if type(value) is not dict:
            raise _InvalidBatch
        _validate_row(value)
        records.append(value)
    return records


def _load_summarizer():
    from tools.probe_batch import summarize
    return summarize


def _encode_summary(summary):
    if not isinstance(summary, dict):
        raise _InvalidBatch
    encoded = json.dumps(
        summary,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(',', ':'),
    )
    return encoded + '\n'


def _write_text(stream, text):
    written = stream.write(text)
    if isinstance(written, int) and written != len(text):
        raise OSError
    stream.flush()


def _fail(stream):
    try:
        if stream is None:
            stream = sys.stderr
        written = stream.write(_ERROR)
        if isinstance(written, int) and written != len(_ERROR):
            return 2
        stream.flush()
    except Exception:
        pass
    return 2


def main(argv=None, stdin=None, stdout=None, stderr=None):
    try:
        if argv is None:
            argv = sys.argv[1:]
        if argv:
            raise _InvalidBatch
        if stdin is None:
            stdin = sys.stdin.buffer
        if stdout is None:
            stdout = sys.stdout
        if stderr is None:
            stderr = sys.stderr

        raw = _read_bounded(stdin)
        records = _parse_batch(raw)
        summarizer = _load_summarizer()
        summary = summarizer(records)
        output = _encode_summary(summary)
        _write_text(stdout, output)
    except Exception:
        return _fail(stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
