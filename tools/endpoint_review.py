"""离线审查单个 UDP 端点快照。

只描述所给快照；不证明进程身份、快照完整性、防火墙、持续隔离或授权。
不包含启动、放行或修改系统的逻辑。
"""
import ipaddress
from collections.abc import Mapping

TARGET_PORT = 37016


def _rejected(reason, target_endpoints=0):
    return {
        "status": "rejected",
        "reason": reason,
        "target_endpoints": target_endpoints,
    }


def _parse_address(value):
    if not isinstance(value, str) or not value.strip():
        return "invalid_address", None
    if "%" in value:
        return "scoped_address", None
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return "invalid_address", None
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return "mapped_ipv6", None
        if getattr(address, "scope_id", None) is not None:
            return "scoped_address", None
    return None, address


def _is_loopback(address):
    if isinstance(address, ipaddress.IPv4Address):
        return address.is_loopback
    return address == ipaddress.IPv6Address("::1")


def review_endpoints(expected_pid, endpoints):
    """审查单次快照中的 UDP 37016 端点；输出只含状态、原因码和目标数量。"""
    if type(expected_pid) is not int or expected_pid <= 0:
        return _rejected("invalid_expected_pid")
    if endpoints is None:
        return _rejected("invalid_snapshot")
    try:
        items = list(endpoints)
    except TypeError:
        return _rejected("invalid_snapshot")
    if not items:
        return _rejected("empty_snapshot")

    target_pids = []
    target_addresses = []
    target_count = 0
    for item in items:
        if not isinstance(item, Mapping):
            return _rejected("invalid_endpoint", target_count)
        if not {"local_port", "owning_pid", "local_address"} <= set(item):
            return _rejected("invalid_endpoint", target_count)
        port = item["local_port"]
        pid = item["owning_pid"]
        address_text = item["local_address"]
        if type(port) is not int or not 0 <= port <= 65535:
            return _rejected("invalid_port", target_count)
        is_target = port == TARGET_PORT
        if is_target:
            target_count += 1
        if type(pid) is not int or pid <= 0:
            return _rejected("invalid_pid", target_count)
        reason, address = _parse_address(address_text)
        if reason is not None:
            return _rejected(reason, target_count)
        if is_target:
            target_pids.append(pid)
            target_addresses.append(address)

    if target_count == 0:
        return _rejected("target_missing")
    if any(pid != expected_pid for pid in target_pids):
        return _rejected("pid_mismatch", target_count)
    if any(address.is_unspecified for address in target_addresses):
        return _rejected("wildcard_address", target_count)
    if not all(_is_loopback(address) for address in target_addresses):
        return _rejected("non_loopback_address", target_count)
    return {
        "status": "loopback_observed",
        "reason": None,
        "target_endpoints": target_count,
    }
