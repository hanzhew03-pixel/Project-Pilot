import unittest
from unittest.mock import patch

from tools.phase1_resources import snapshot, summarize


def sample(tick, *processes):
    return dict(cores=4, frequency=1000, rows=[
        dict(pid=pid, start=start, tick=tick, cpu=seconds * 10_000_000,
             memory=mib * 2**20)
        for pid, start, seconds, mib in processes
    ])


class ResourceTests(unittest.TestCase):
    def test_separate_processes_and_peak(self):
        lines = summarize([
            sample(100, (1, 10, 0, 120), (2, 11, 1, 10)),
            sample(2100, (2, 11, 5, 40), (1, 10, 1, 90)),
        ])
        self.assertIn("12.50%", lines[0])
        self.assertIn("120.0 MiB", lines[0])
        self.assertIn("50.00%", lines[1])

    def test_pid_reuse(self):
        lines = summarize([sample(1, (1, 10, 1, 20)), sample(2, (1, 11, 2, 20))])
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("未验证", line)

    def test_empty(self):
        self.assertEqual(summarize([sample(1), sample(2)]), [])

    def test_missing_interval(self):
        line, = summarize([sample(1, (2, 1, 1, 12)), sample(2),
                           sample(4001, (2, 1, 3, 12))])
        self.assertIn("2/3", line)
        self.assertIn("12.50%", line)

    @patch.dict("os.environ", {"SystemRoot": "Windows"})
    @patch("subprocess.run")
    def test_json_transport(self, run):
        run.return_value.stdout = b'{"rows":[],"frequency":1000,"cores":4}\r\n'
        self.assertEqual(snapshot()["rows"], [])
        self.assertIn("-NoProfile", run.call_args.args[0])
