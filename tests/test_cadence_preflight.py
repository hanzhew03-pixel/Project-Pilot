import unittest

from tools.cadence_preflight import StartupEvidence, candidate_text, init_record
from tools.cadence_probe import render
from tools.stage_jump_probe import SCRIPT

BATCH = "a" * 32
RECORD = init_record(BATCH)
LOOPBACK = ((123, "127.0.0.1"),)


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.run_state = StartupEvidence(BATCH, 123, 100)

    def check(self, t, alive=True, marker=RECORD, endpoints=LOOPBACK):
        return self.run_state.check(now_ns=t, handle_alive=alive, marker=marker, endpoints=endpoints)

    def test_candidate_only_in_init(self):
        text = candidate_text(BATCH)
        self.assertEqual(text.count("NSSaveFile("), 1)
        init = text.split("void function PP_Live_Init()")[1].split("void function PP_Live_Destroy()")[0]
        self.assertIn(RECORD.decode("ascii"), init)
        self.assertIn('GetMapName() == "mp_angel_city"', init)
        self.assertLess(init.index("AddCallback_OnPlayerRespawned"), init.index("NSSaveFile("))
        self.assertNotIn(b"NSSaveFile", render(BATCH)[SCRIPT])
        with self.assertRaises(ValueError):
            candidate_text('bad"')

    def test_only_current_complete_evidence(self):
        self.assertEqual(self.check(1, marker=None), "waiting")
        self.assertEqual(self.check(2, marker=RECORD[:-1]), "waiting")
        self.assertEqual(self.check(3, endpoints=None), "waiting")
        self.assertEqual(self.check(4, endpoints=()), "waiting")
        self.assertEqual(self.check(5), "candidate")
        self.assertEqual(self.check(6, marker=None), "waiting")
        self.assertEqual(self.check(7, alive=False), "process_not_confirmed")
        self.assertEqual(self.check(8), "process_not_confirmed")

    def test_stale_partial_and_post_spawn_signals(self):
        for record in (init_record("b" * 32), RECORD + b"extra", b"PP_CAD1 START", b"READY"):
            with self.subTest(record=record):
                self.run_state = StartupEvidence(BATCH, 123, 100)
                self.assertEqual(self.check(1, marker=record), "marker_mismatch")
                self.assertEqual(self.check(2), "marker_mismatch")

    def test_conflicting_bindings(self):
        for endpoints in (((456, "127.0.0.1"),), ((123, "0.0.0.0"),),
                          LOOPBACK + ((123, "::"),)):
            self.run_state = StartupEvidence(BATCH, 123, 100)
            self.assertEqual(self.check(1, endpoints=endpoints), "binding_conflict")
            self.assertEqual(self.check(2), "binding_conflict")

    def test_timeout_beats_late_signal_and_exit(self):
        self.assertEqual(self.check(99, marker=b""), "waiting")
        self.assertEqual(self.check(100), "timeout")
        self.assertEqual(self.check(101, alive=False), "timeout")

    def test_clock_reversal(self):
        self.assertEqual(self.check(10, marker=None), "waiting")
        self.assertEqual(self.check(9), "clock_error")
