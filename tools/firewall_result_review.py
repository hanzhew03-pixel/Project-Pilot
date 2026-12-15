"""离线核验临时阻止脚本的父进程结构化结果（设计原型；不调用真实防火墙）。"""
from pathlib import Path
import os
import re
import stat

ATTEMPT_RE = re.compile(r"\A[0-9a-f]{32}\Z")
RULE_PREFIX = "ProjectPilot.TempBlock.37016."

RESULT_FIELDS = (
    "ATTEMPT_ID",
    "RULE_NAME",
    "CREATE_STARTED",
    "PLAN_RESULT",
    "PLAN_REASON",
    "CLEANUP_STATUS",
    "RESIDUE",
)
CREATE_STARTED_VALUES = frozenset({"True", "False"})
PLAN_RESULT_VALUES = frozenset({"ok", "aborted", "cleanup_failed", "failed"})
PLAN_REASON_VALUES = frozenset({
    "address_list_invalid", "attempt_record_failed", "create_failed",
    "effective_not_confirmed", "effective_rule_mismatch",
    "invalid_attempt_id", "name_conflict", "none", "policy_unavailable",
    "port_check_failed", "port_in_use", "residue_found", "rule_mismatch",
    "rule_query_failed", "store_mismatch", "timeout", "unexpected_failure",
})
CLEANUP_STATUS_VALUES = frozenset({
    "cleanup_failed", "cleanup_query_failed", "not_created", "not_run",
    "nothing_to_remove", "ok", "persistent_duplicate", "persistent_mismatch",
    "persistent_missing", "residue", "residue_query_failed",
})
RESIDUE_VALUES = frozenset({"true", "false", "unknown"})

PRECREATE_ABORT_REASONS = frozenset({
    "port_check_failed", "port_in_use", "address_list_invalid",
    "policy_unavailable", "rule_query_failed", "name_conflict",
    "residue_found", "attempt_record_failed", "timeout",
    "unexpected_failure",
})
AFTER_CREATE_CLEAN_ABORT_REASONS = frozenset({
    "rule_query_failed", "timeout", "store_mismatch",
    "effective_rule_mismatch", "unexpected_failure",
})
ANOMALY_CLEANUP_STATUSES = frozenset({
    "cleanup_failed", "cleanup_query_failed", "residue_query_failed",
    "persistent_missing", "persistent_duplicate", "persistent_mismatch",
    "residue",
})

CLASSIFICATIONS = frozenset({
    "success", "aborted_before_create", "effective_unconfirmed",
    "aborted_after_create_cleaned", "cleanup_anomaly", "unknown",
})
REASON_CODES = frozenset({
    "exit20_fields_match",
    "exit21_aborted_before_create",
    "exit21_effective_not_confirmed",
    "exit21_aborted_after_create_cleaned",
    "exit22_cleanup_anomaly",
    "missing_output",
    "invalid_encoding",
    "invalid_format",
    "duplicate_field",
    "missing_field",
    "unexpected_field",
    "invalid_enum",
    "invalid_combination",
    "stale_attempt",
    "stale_rule_name",
    "exit_code_mismatch",
    "exit_code_unexpected",
    "invalid_expected_attempt",
    "invalid_expected_exit",
    "path_unsafe",
    "read_error",
})
MAX_RESULT_BYTES = 4096


def _unknown(reason_code, exit_code=None):
    return {
        "classification": "unknown",
        "reason_code": reason_code,
        "exit_code": exit_code,
        "fields": None,
    }


def _known(classification, reason_code, exit_code, fields):
    return {
        "classification": classification,
        "reason_code": reason_code,
        "exit_code": exit_code,
        "fields": dict(fields),
    }


def _is_reparse(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attributes = getattr(info, "st_file_attributes", 0)
    flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attributes & flag) or os.path.islink(path)


def _cleanup_residue_compatible(cleanup, residue):
    if cleanup in ("ok", "nothing_to_remove"):
        return residue == "false"
    if cleanup == "residue":
        return residue == "true"
    return residue == "unknown"


def _classify(fields, exit_code, expected_attempt_id):
    create = fields["CREATE_STARTED"] == "True"
    plan = fields["PLAN_RESULT"]
    reason = fields["PLAN_REASON"]
    cleanup = fields["CLEANUP_STATUS"]
    residue = fields["RESIDUE"]
    if not _cleanup_residue_compatible(cleanup, residue):
        return _unknown("invalid_combination", exit_code)

    classification = None
    reason_code = None
    contract_exit = None
    if create and plan == "ok" and reason == "none" and cleanup == "ok" and residue == "false":
        classification = "success"
        reason_code = "exit20_fields_match"
        contract_exit = 20
    elif (not create and plan == "aborted" and
          reason in PRECREATE_ABORT_REASONS and
          cleanup == "nothing_to_remove" and residue == "false"):
        classification = "aborted_before_create"
        reason_code = "exit21_aborted_before_create"
        contract_exit = 21
    elif (create and plan == "aborted" and cleanup == "ok" and
          residue == "false" and reason == "effective_not_confirmed"):
        classification = "effective_unconfirmed"
        reason_code = "exit21_effective_not_confirmed"
        contract_exit = 21
    elif (create and plan == "aborted" and cleanup == "ok" and
          residue == "false" and reason in AFTER_CREATE_CLEAN_ABORT_REASONS):
        classification = "aborted_after_create_cleaned"
        reason_code = "exit21_aborted_after_create_cleaned"
        contract_exit = 21
    elif (create and plan == "cleanup_failed" and reason == "none" and
          cleanup in ANOMALY_CLEANUP_STATUSES and
          _cleanup_residue_compatible(cleanup, residue)):
        classification = "cleanup_anomaly"
        reason_code = "exit22_cleanup_anomaly"
        contract_exit = 22
    elif (plan == "aborted" and reason in PLAN_REASON_VALUES and
          reason not in ("none", "invalid_attempt_id")):
        if create and cleanup in ANOMALY_CLEANUP_STATUSES and \
                _cleanup_residue_compatible(cleanup, residue):
            classification = "cleanup_anomaly"
            reason_code = "exit22_cleanup_anomaly"
            contract_exit = 22
        elif (not create and cleanup in {
            "cleanup_query_failed", "not_created", "cleanup_failed"
        } and residue == "unknown" and
                reason in PRECREATE_ABORT_REASONS):
            classification = "cleanup_anomaly"
            reason_code = "exit22_cleanup_anomaly"
            contract_exit = 22
    if classification is None or contract_exit != exit_code:
        if classification is not None:
            return _unknown("exit_code_mismatch", exit_code)
        return _unknown("invalid_combination", exit_code)
    return _known(classification, reason_code, exit_code, fields)


def review_result_text(text, expected_attempt_id, exit_code):
    """核验固定输出文本；仅返回固定枚举与结构化字段，不回显原始文本。"""
    if not isinstance(expected_attempt_id, str) or not ATTEMPT_RE.fullmatch(
            expected_attempt_id):
        return _unknown("invalid_expected_attempt", exit_code)
    if type(exit_code) is not int:
        return _unknown("invalid_expected_exit", exit_code)
    if exit_code not in (20, 21, 22):
        return _unknown("exit_code_unexpected", exit_code)
    if text is None or not isinstance(text, str) or text == "":
        return _unknown("missing_output", exit_code)
    normalized = text.replace("\r\n", "\n")
    if "\r" in normalized:
        return _unknown("invalid_format", exit_code)
    if "\x00" in normalized or any(
            ord(ch) > 127 or (ord(ch) < 32 and ch != "\n")
            for ch in normalized):
        return _unknown("invalid_encoding", exit_code)
    lines = normalized.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or any(line == "" for line in lines):
        return _unknown("missing_output" if not lines else "invalid_format",
                        exit_code)
    fields = {}
    for line in lines:
        key, sep, value = line.partition("=")
        if sep != "=" or not re.fullmatch(r"[A-Z_]+", key):
            return _unknown("invalid_format", exit_code)
        if key not in RESULT_FIELDS:
            return _unknown("unexpected_field", exit_code)
        if key in fields:
            return _unknown("duplicate_field", exit_code)
        fields[key] = value
    if any(field not in fields for field in RESULT_FIELDS):
        return _unknown("missing_field", exit_code)
    if fields["ATTEMPT_ID"] != expected_attempt_id:
        return _unknown("stale_attempt", exit_code)
    if fields["RULE_NAME"] != RULE_PREFIX + expected_attempt_id:
        return _unknown("stale_rule_name", exit_code)
    if fields["CREATE_STARTED"] not in CREATE_STARTED_VALUES:
        return _unknown("invalid_enum", exit_code)
    if fields["PLAN_RESULT"] not in PLAN_RESULT_VALUES:
        return _unknown("invalid_enum", exit_code)
    if fields["PLAN_REASON"] not in PLAN_REASON_VALUES:
        return _unknown("invalid_enum", exit_code)
    if fields["CLEANUP_STATUS"] not in CLEANUP_STATUS_VALUES:
        return _unknown("invalid_enum", exit_code)
    if fields["RESIDUE"] not in RESIDUE_VALUES:
        return _unknown("invalid_enum", exit_code)
    return _classify(fields, exit_code, expected_attempt_id)


def review_result_bytes(data, expected_attempt_id, exit_code):
    if data is None:
        return _unknown("missing_output", exit_code)
    if not isinstance(data, (bytes, bytearray)):
        return _unknown("invalid_format", exit_code)
    if len(data) > MAX_RESULT_BYTES:
        return _unknown("invalid_format", exit_code)
    try:
        text = bytes(data).decode("utf-8-sig")
    except UnicodeDecodeError:
        return _unknown("invalid_encoding", exit_code)
    return review_result_text(text, expected_attempt_id, exit_code)


def review_result_file(path, expected_attempt_id, exit_code):
    target = Path(path)
    try:
        info = os.lstat(target)
    except FileNotFoundError:
        return _unknown("missing_output", exit_code)
    except OSError:
        return _unknown("read_error", exit_code)
    attributes = getattr(info, "st_file_attributes", 0)
    flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if attributes & flag or os.path.islink(target) or not stat.S_ISREG(info.st_mode):
        return _unknown("path_unsafe", exit_code)
    if info.st_size > MAX_RESULT_BYTES:
        return _unknown("invalid_format", exit_code)
    try:
        data = target.read_bytes()
    except FileNotFoundError:
        return _unknown("missing_output", exit_code)
    except OSError:
        return _unknown("read_error", exit_code)
    return review_result_bytes(data, expected_attempt_id, exit_code)


def build_capture_wrapper(body, attempt_id, capture_path):
    """供未来审查的父进程捕获构造原型：保留退出码，把子输出重定向到临时文件。"""
    if not isinstance(attempt_id, str) or not ATTEMPT_RE.fullmatch(attempt_id):
        raise ValueError("invalid attempt id")
    escaped = str(capture_path).replace("'", "''")
    return (
        "& { & {\n" + body + "\n} -AttemptId '" + attempt_id +
        "' } 2>&1 | Out-File -LiteralPath '" + escaped + "' -Encoding utf8"
    )
