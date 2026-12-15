"""Synthetic-only read-only audit rules for a temporary block attempt snapshot."""
import inspect
import json
import re
import unittest

ATTEMPT_RE = re.compile(r"\A[0-9a-f]{32}\Z")
RECORD_RE = re.compile(
    r"PP_TEMP_BLOCK_ATTEMPT_V1\|ID=([0-9a-f]{32})\|STATE=ATTEMPTED"
)
ATTEMPT = "a" * 32
OTHER_ATTEMPT = "b" * 32
RECORD_TEXT = "PP_TEMP_BLOCK_ATTEMPT_V1|ID=" + ATTEMPT + "|STATE=ATTEMPTED"


def observe_store(snapshot, key):
    """Return (valid, count, seen) for one store in a synthetic snapshot."""
    if type(snapshot) is not dict:
        return False, None, False
    store = snapshot.get(key)
    if type(store) is not dict:
        return False, None, False
    query = store.get("query")
    count = store.get("count")
    if type(count) is not int or count < 0:
        return False, None, False
    # Partial results can warn, but cannot establish an exact count.
    if (type(query) is not str or query != "ok"
            or store.keys() != {"query", "count"}
            or not snapshot.keys() <= {"persistent", "active"}):
        return False, None, count > 0
    return True, count, count > 0


def evaluate_readonly_audit(attempt_id, record_text, snapshot):
    """Classify one synthetic read-only snapshot; never a deletion or isolation proof."""
    attempt_valid = type(attempt_id) is str and ATTEMPT_RE.fullmatch(attempt_id) is not None
    record_state = "invalid"
    if record_text is None:
        record_state = "missing"
    elif type(record_text) is str:
        expected = "PP_TEMP_BLOCK_ATTEMPT_V1|ID=" + (attempt_id if type(attempt_id) is str else "") + "|STATE=ATTEMPTED"
        if attempt_valid and record_text == expected:
            record_state = "bound"
        else:
            match = RECORD_RE.fullmatch(record_text)
            if match is not None:
                record_state = "id_mismatch"
    record_bound = attempt_valid and record_state == "bound"

    persistent_valid, persistent_count, persistent_seen = observe_store(
        snapshot, "persistent"
    )
    active_valid, active_count, active_seen = observe_store(snapshot, "active")
    counts_valid = persistent_valid and active_valid
    query_unknown = not counts_valid
    object_seen = persistent_seen or active_seen

    if object_seen:
        status = "object_seen"
    elif not attempt_valid:
        status = "attempt_invalid"
    elif record_state == "missing":
        status = "record_missing"
    elif record_state == "id_mismatch":
        status = "record_id_mismatch"
    elif record_state == "invalid":
        status = "record_invalid"
    elif query_unknown:
        status = "query_unknown"
    else:
        status = "no_residue_in_snapshot"

    return {
        "status": status,
        "object_seen": bool(object_seen),
        "query_unknown": bool(query_unknown),
        "record_bound": bool(record_bound),
        "record_state": record_state,
        "counts_valid": bool(counts_valid),
        "persistent_count": persistent_count,
        "active_count": active_count,
        "deletion_permitted": False,
        "isolation_proven": False,
    }


def snapshot(persistent=None, active=None):
    data = {}
    if persistent is not None:
        data["persistent"] = persistent
    if active is not None:
        data["active"] = active
    return data


def store(query="ok", count=0, include_count=True, **extra):
    data = {"query": query}
    if include_count:
        data["count"] = count
    data.update(extra)
    return data


OK_ZERO = {"persistent": store(), "active": store()}
CLEAN_CASES = (
    (
        "bound_both_zero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(), "active": store()},
        "no_residue_in_snapshot",
        False,
        False,
        True,
        True,
        (0, 0),
    ),
    (
        "active_only_nonzero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(), "active": store(count=1)},
        "object_seen",
        True,
        False,
        True,
        True,
        (0, 1),
    ),
    (
        "persistent_only_nonzero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=1), "active": store()},
        "object_seen",
        True,
        False,
        True,
        True,
        (1, 0),
    ),
    (
        "both_nonzero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=2), "active": store(count=3)},
        "object_seen",
        True,
        False,
        True,
        True,
        (2, 3),
    ),
    (
        "persistent_failed_active_zero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(query="failed"), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "active_failed_persistent_zero",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(), "active": store(query="failed")},
        "query_unknown",
        False,
        True,
        True,
        False,
        (0, None),
    ),
    (
        "both_failed",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(query="failed"), "active": store(query="failed")},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, None),
    ),
    (
        "active_seen_persistent_failed",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(query="failed"), "active": store(count=1)},
        "object_seen",
        True,
        True,
        True,
        False,
        (None, 1),
    ),
    (
        "persistent_seen_active_failed",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=1), "active": store(query="failed")},
        "object_seen",
        True,
        True,
        True,
        False,
        (1, None),
    ),
    (
        "record_missing_both_zero",
        ATTEMPT,
        None,
        {"persistent": store(), "active": store()},
        "record_missing",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "record_missing_active_seen",
        ATTEMPT,
        None,
        {"persistent": store(), "active": store(count=1)},
        "object_seen",
        True,
        False,
        False,
        True,
        (0, 1),
    ),
    (
        "record_other_id",
        ATTEMPT,
        "PP_TEMP_BLOCK_ATTEMPT_V1|ID=" + OTHER_ATTEMPT + "|STATE=ATTEMPTED",
        {"persistent": store(), "active": store()},
        "record_id_mismatch",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "record_extra_newline",
        ATTEMPT,
        RECORD_TEXT + "\n",
        {"persistent": store(), "active": store()},
        "record_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "record_wrong_state",
        ATTEMPT,
        "PP_TEMP_BLOCK_ATTEMPT_V1|ID=" + ATTEMPT + "|STATE=DONE",
        {"persistent": store(), "active": store()},
        "record_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "record_empty",
        ATTEMPT,
        "",
        {"persistent": store(), "active": store()},
        "record_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "record_non_string",
        ATTEMPT,
        {"text": RECORD_TEXT},
        {"persistent": store(), "active": store()},
        "record_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "attempt_uppercase",
        "A" * 32,
        RECORD_TEXT,
        {"persistent": store(), "active": store()},
        "attempt_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "attempt_short",
        "a" * 31,
        RECORD_TEXT,
        {"persistent": store(), "active": store()},
        "attempt_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "attempt_non_string",
        None,
        RECORD_TEXT,
        {"persistent": store(), "active": store()},
        "attempt_invalid",
        False,
        False,
        False,
        True,
        (0, 0),
    ),
    (
        "negative_persistent_count",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=-1), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "negative_active_count",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(), "active": store(count=-5)},
        "query_unknown",
        False,
        True,
        True,
        False,
        (0, None),
    ),
    (
        "bool_count_true",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=True), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "bool_count_false",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=False), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "float_count",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=0.0), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "string_count",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count="0"), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "none_count",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(count=None), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "missing_count_key",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(include_count=False), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "query_missing",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": {"count": 0}, "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "query_case_mismatch",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(query="OK"), "active": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, 0),
    ),
    (
        "missing_active_store",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store()},
        "query_unknown",
        False,
        True,
        True,
        False,
        (0, None),
    ),
    (
        "store_not_dict",
        ATTEMPT,
        RECORD_TEXT,
        {"persistent": store(), "active": 0},
        "query_unknown",
        False,
        True,
        True,
        False,
        (0, None),
    ),
    (
        "snapshot_not_dict",
        ATTEMPT,
        RECORD_TEXT,
        [],
        "query_unknown",
        False,
        True,
        True,
        False,
        (None, None),
    ),
    (
        "record_missing_and_query_failed",
        ATTEMPT,
        None,
        {"persistent": store(query="failed"), "active": store()},
        "record_missing",
        False,
        True,
        False,
        False,
        (None, 0),
    ),
    (
        "record_mismatch_and_query_failed",
        ATTEMPT,
        "PP_TEMP_BLOCK_ATTEMPT_V1|ID=" + OTHER_ATTEMPT + "|STATE=ATTEMPTED",
        {"persistent": store(query="failed"), "active": store()},
        "record_id_mismatch",
        False,
        True,
        False,
        False,
        (None, 0),
    ),
)


class ReadonlyAuditTests(unittest.TestCase):
    def test_table_driven_snapshots(self):
        for (name, attempt_id, record_text, snap, status, seen, unknown,
             bound, valid, counts) in CLEAN_CASES:
            with self.subTest(name=name):
                result = evaluate_readonly_audit(attempt_id, record_text, snap)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["object_seen"], seen)
                self.assertEqual(result["query_unknown"], unknown)
                self.assertEqual(result["record_bound"], bound)
                self.assertEqual(result["counts_valid"], valid)
                self.assertEqual(
                    (result["persistent_count"], result["active_count"]),
                    counts,
                )
                self.assertFalse(result["deletion_permitted"])
                self.assertFalse(result["isolation_proven"])
                json.dumps(result)

    def test_unexpected_snapshot_metadata_cannot_clear_an_attempt(self):
        for snap in (dict(OK_ZERO, attempt_id=OTHER_ATTEMPT),
                     snapshot(store(attempt_id=OTHER_ATTEMPT), store()),
                     snapshot(store(), store(round_id="stale"))):
            result = evaluate_readonly_audit(ATTEMPT, RECORD_TEXT, snap)
            self.assertEqual(result["status"], "query_unknown")
            self.assertFalse(result["counts_valid"])

    def test_partial_positive_counts_warn_without_certifying_totals(self):
        for partial in (store("failed", 1), store("ok", 1, extra=True)):
            for snap in (snapshot(partial, store()), snapshot(store(), partial)):
                result = evaluate_readonly_audit(ATTEMPT, RECORD_TEXT, snap)
                self.assertEqual(result["status"], "object_seen")
                self.assertTrue(result["query_unknown"])
                self.assertFalse(result["counts_valid"])
                self.assertFalse(result["deletion_permitted"])
                self.assertFalse(result["isolation_proven"])

    def test_only_fully_valid_snapshot_hints_no_residue(self):
        allowed = {
            "no_residue_in_snapshot",
        }
        hits = []
        for (name, attempt_id, record_text, snap, status, *_rest) in CLEAN_CASES:
            result = evaluate_readonly_audit(attempt_id, record_text, snap)
            if result["status"] in allowed:
                hits.append(name)
                self.assertEqual(status, "no_residue_in_snapshot")
                self.assertTrue(result["record_bound"])
                self.assertTrue(result["counts_valid"])
                self.assertFalse(result["object_seen"])
                self.assertFalse(result["query_unknown"])
                self.assertEqual(result["persistent_count"], 0)
                self.assertEqual(result["active_count"], 0)
        self.assertEqual(hits, ["bound_both_zero"])

    def test_function_has_no_exit_code_or_system_inputs(self):
        signature = inspect.signature(evaluate_readonly_audit)
        self.assertEqual(
            list(signature.parameters),
            ["attempt_id", "record_text", "snapshot"],
        )
        source = inspect.getsource(evaluate_readonly_audit)
        for forbidden in (
            "exit_code", "subprocess", "open(", "Path(", "os.",
            "socket", "urlopen", "Win32", "Get-Net", "Get-Content",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIsNone(evaluate_readonly_audit(
            ATTEMPT, RECORD_TEXT, OK_ZERO
        ).get("exit_code"))

    def test_no_residue_hint_does_not_infer_created_or_cleaned(self):
        missing = evaluate_readonly_audit(ATTEMPT, None, OK_ZERO)
        self.assertEqual(missing["status"], "record_missing")
        self.assertNotEqual(missing["status"], "no_residue_in_snapshot")
        self.assertFalse(missing["record_bound"])
        self.assertNotIn("created", missing)
        self.assertNotIn("cleaned", missing)
        clean = evaluate_readonly_audit(ATTEMPT, RECORD_TEXT, OK_ZERO)
        self.assertEqual(clean["status"], "no_residue_in_snapshot")
        self.assertFalse(clean["deletion_permitted"])
        self.assertFalse(clean["isolation_proven"])
        self.assertNotIn("created", clean)
        self.assertNotIn("cleaned", clean)


if __name__ == "__main__":
    unittest.main()
