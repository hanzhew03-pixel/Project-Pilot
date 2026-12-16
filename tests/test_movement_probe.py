import json
import unittest
from tools.movement_probe import probe, NEUTRAL


def samples(n=121):
    for i in range(n):
        yield json.dumps(dict(version=1, session="demo", source="server",
            map="mp_angel_city", seq=i, time_s=i/20,
            position=[max(0, min(i-20, 10)), 0, 0],
            velocity=[0, 0, 10 if i == 61 else 0],
            grounded=not 61 <= i < 70, wall_running=None,
            jump_pressed=None, forward=int(20 < i <= 30), right=0))


class ProbeTests(unittest.TestCase):
    def test_sequence(self):
        calls = []
        result = probe(samples(), lambda i,a: calls.append(a) is None,
                       lambda: calls.append("released"))
        self.assertEqual(calls, [NEUTRAL]*20 + [(1,0,False)]*10 +
                         [NEUTRAL]*30 + [(0,0,True)] + [NEUTRAL]*59 + ["released"])
        self.assertEqual(result, dict(samples=121, forward=True, stopped=True,
                         jump_sent=True, airborne=True, landed=True))

    def test_no_axis_no_claim(self):
        def missing():
            for line in samples():
                row = json.loads(line)
                row["forward"] = None
                yield json.dumps(row)
        result = probe(missing(), lambda *_: True, lambda: None)
        self.assertFalse(any(v for k,v in result.items() if k != "samples"))

    def test_abort_releases(self):
        for stream, ack in [(samples(1), True), (samples(), 1), (["{}"], True),
                            (samples(0), True)]:
            seen = []
            with self.assertRaises((ValueError, RuntimeError)):
                probe(stream, lambda *_: ack, lambda: seen.append(True))
            self.assertEqual(seen, [True])

    def test_gap_releases_before_more_input(self):
        rows = list(samples(2))
        row = json.loads(rows[1])
        row["time_s"] = 0.3
        seen = []
        with self.assertRaisesRegex(ValueError, "sampling_gap"):
            probe([rows[0], json.dumps(row)], lambda i,a: seen.append(a) is None,
                  lambda: seen.append("released"))
        self.assertEqual(seen, [NEUTRAL, "released"])
