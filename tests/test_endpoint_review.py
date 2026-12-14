import json
from pathlib import Path
import unittest

from tools.endpoint_review import review_endpoints

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "tools" / "endpoint_review.py"
EXPECTED_PID = 4242


def endpoint(port=37016, pid=EXPECTED_PID, address="127.0.0.1"):
    return {
        "local_port": port,
        "owning_pid": pid,
        "local_address": address,
    }


def review(*items, expected_pid=EXPECTED_PID):
    return review_endpoints(expected_pid, list(items))


class EndpointReviewTests(unittest.TestCase):
    def assert_rejected(self, result, reason, target_endpoints=0):
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["target_endpoints"], target_endpoints)

    def test_dual_stack_loopback_same_pid(self):
        result = review(
            endpoint(address="127.0.0.1"),
            endpoint(address="::1"),
        )
        self.assertEqual(result["status"], "loopback_observed")
        self.assertIsNone(result["reason"])
        self.assertEqual(result["target_endpoints"], 2)

    def test_ipv4_loopback_range(self):
        result = review(endpoint(address="127.0.0.2"))
        self.assertEqual(result["status"], "loopback_observed")
        self.assertEqual(result["target_endpoints"], 1)

    def test_wildcard_and_loopback_mixed(self):
        result = review(
            endpoint(address="0.0.0.0"),
            endpoint(address="127.0.0.1"),
        )
        self.assert_rejected(result, "wildcard_address", 2)

    def test_ipv6_wildcard(self):
        self.assert_rejected(
            review(endpoint(address="::")), "wildcard_address", 1
        )

    def test_non_loopback_addresses(self):
        for address in ("192.168.1.10", "10.0.0.1", "::2"):
            with self.subTest(address=address):
                self.assert_rejected(
                    review(endpoint(address=address)),
                    "non_loopback_address",
                    1,
                )

    def test_other_pid(self):
        self.assert_rejected(
            review(endpoint(pid=9999)), "pid_mismatch", 1
        )

    def test_same_port_mixed_pids(self):
        result = review(
            endpoint(pid=EXPECTED_PID),
            endpoint(pid=9999),
        )
        self.assert_rejected(result, "pid_mismatch", 2)

    def test_ipv4_mapped_ipv6_rejected(self):
        for address in ("::ffff:127.0.0.1", "::ffff:0.0.0.0"):
            with self.subTest(address=address):
                self.assert_rejected(
                    review(endpoint(address=address)), "mapped_ipv6", 1
                )

    def test_scoped_addresses_rejected(self):
        for address in ("fe80::1%1", "::1%1"):
            with self.subTest(address=address):
                self.assert_rejected(
                    review(endpoint(address=address)), "scoped_address", 1
                )

    def test_invalid_addresses(self):
        for address in ("localhost", "127.0.0.1.0", "", None):
            with self.subTest(address=address):
                self.assert_rejected(
                    review(endpoint(address=address)), "invalid_address", 1
                )

    def test_invalid_expected_pid(self):
        for value in (True, 0, -1, "4242", 4242.0):
            with self.subTest(value=value):
                self.assert_rejected(
                    review_endpoints(value, [endpoint()]),
                    "invalid_expected_pid",
                    0,
                )

    def test_bool_port_and_pid_rejected(self):
        self.assert_rejected(
            review(endpoint(port=True)), "invalid_port", 0
        )
        self.assert_rejected(
            review(endpoint(pid=True)), "invalid_pid", 1
        )

    def test_invalid_port_values(self):
        for value in (-1, 65536, 37016.0, "37016"):
            with self.subTest(value=value):
                self.assert_rejected(
                    review(endpoint(port=value)), "invalid_port", 0
                )

    def test_invalid_pid_values(self):
        for value in (0, -1, 1.0, "4242"):
            with self.subTest(value=value):
                self.assert_rejected(
                    review(endpoint(pid=value)), "invalid_pid", 1
                )

    def test_target_missing(self):
        self.assert_rejected(
            review(endpoint(port=37017)), "target_missing", 0
        )

    def test_empty_snapshot_and_none(self):
        self.assert_rejected(review_endpoints(EXPECTED_PID, []),
                             "empty_snapshot", 0)
        self.assert_rejected(review_endpoints(EXPECTED_PID, None),
                             "invalid_snapshot", 0)

    def test_unrelated_port_is_not_target_evidence(self):
        result = review(
            endpoint(port=37017, pid=4, address="0.0.0.0"),
            endpoint(address="127.0.0.1"),
        )
        self.assertEqual(result["status"], "loopback_observed")
        self.assertEqual(result["target_endpoints"], 1)

    def test_unrelated_malformed_entry_rejected(self):
        self.assert_rejected(
            review(endpoint(port=37017, address=None)),
            "invalid_address",
            0,
        )
        self.assert_rejected(
            review(endpoint(port=70000)),
            "invalid_port",
            0,
        )

    def test_missing_keys_and_non_mapping(self):
        for item in (
            {"local_port": 37016, "owning_pid": EXPECTED_PID},
            {"local_port": 37016, "local_address": "127.0.0.1"},
            {"owning_pid": EXPECTED_PID, "local_address": "127.0.0.1"},
            "not-a-mapping",
        ):
            with self.subTest(item=item):
                self.assert_rejected(
                    review_endpoints(EXPECTED_PID, [item]),
                    "invalid_endpoint",
                    0,
                )

    def test_output_is_redacted(self):
        result = review(
            endpoint(pid=EXPECTED_PID, address="127.0.0.1"),
        )
        dump = json.dumps(result)
        self.assertEqual(
            set(result), {"status", "reason", "target_endpoints"}
        )
        self.assertNotIn(str(EXPECTED_PID), dump)
        self.assertNotIn("127.0.0.1", dump)
        self.assertNotIn("local_port", dump)

    def test_multiple_targets_and_unrelated(self):
        result = review(
            endpoint(address="127.0.0.1"),
            endpoint(address="::1"),
            endpoint(port=53, pid=4, address="0.0.0.0"),
            endpoint(port=5353, pid=5, address="::"),
        )
        self.assertEqual(result["status"], "loopback_observed")
        self.assertEqual(result["target_endpoints"], 2)

    def test_module_has_no_system_side_effects(self):
        source = MODULE.read_text(encoding="utf-8")
        for marker in (
            "subprocess", "socket", "os.system", "Popen",
            "Start-Process", "open(",
        ):
            self.assertNotIn(marker, source)


if __name__ == "__main__":
    unittest.main()
