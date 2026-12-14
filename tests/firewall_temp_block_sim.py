"""纯模拟的 UDP 37016 临时规则流程；不调用任何系统命令。"""
TOKEN = "SIMTOKEN"
RULE_NAME = "ProjectPilot.TempBlock.37016." + TOKEN
DISPLAY_NAME = "Project Pilot temporary 37016 inbound block " + TOKEN
DESCRIPTION = "ProjectPilot.TempBlock.37016; owner=" + TOKEN
ADDRESSES = tuple(f"addr-{i}" for i in range(136))


class Abort(Exception):
    pass


class Timeout(Exception):
    pass


class FakeFirewall:
    def __init__(self):
        self.udp = []
        self.persistent = {}
        self.active = {}
        self.profiles = ["Domain", "Private", "Public"]
        self.profiles_enabled = True
        self.clock = 0
        self.clock_after_create = None
        self.create_fail_before = False
        self.create_fail_after = False
        self.effective_bad = False
        self.persistent_bad = False
        self.query_fail_precheck = False
        self.query_fail_after_create = False
        self.active_query_fail = False
        self.active_missing = False
        self.remove_fails = False
        self.residue_after_remove = False
        self.owner_mismatch = False
        self.removed = []
        self.created = 0

    def get_udp(self, port):
        return list(self.udp)

    def get_profiles(self, store):
        if not self.profiles_enabled:
            raise RuntimeError("profiles unavailable")
        return list(self.profiles)

    def get_rules(self, store, name=None, display_prefix=None):
        if self.query_fail_precheck:
            raise RuntimeError("query failed")
        if self.query_fail_after_create and self.created > 0:
            raise RuntimeError("query failed after create")
        if store == "ActiveStore" and self.active_query_fail:
            raise RuntimeError("active query failed")
        source = self.persistent if store == "PersistentStore" else self.active
        rows = list(source.values())
        if name is not None:
            rows = [row for row in rows if row["name"] == name]
        if display_prefix is not None:
            rows = [row for row in rows if row["display"].startswith(display_prefix)]
        return rows

    def create_rule(self):
        if self.create_fail_before:
            raise RuntimeError("create failed before")
        description = DESCRIPTION + "-changed" if self.owner_mismatch else DESCRIPTION
        rule = {
            "name": RULE_NAME,
            "display": DISPLAY_NAME,
            "description": description,
            "direction": "Inbound",
            "action": "Block",
            "enabled": "True",
            "profile": "Any",
            "protocol": "UDP",
            "local_port": 37016,
            "remote_port": "Any",
            "remote": list(ADDRESSES),
            "local": "Any",
            "program": "Any",
            "service": "Any",
            "iface": "Any",
            "iftype": "Any",
        }
        self.persistent[RULE_NAME] = rule
        if self.persistent_bad:
            self.persistent[RULE_NAME]["remote"] = list(ADDRESSES[:-1])
        if not self.active_missing:
            active_rule = {
                key: (list(value) if isinstance(value, list) else value)
                for key, value in self.persistent[RULE_NAME].items()
            }
            if self.effective_bad:
                active_rule["protocol"] = "TCP"
            self.active[RULE_NAME] = active_rule
        self.created += 1
        if self.clock_after_create is not None:
            self.clock = self.clock_after_create
        if self.create_fail_after:
            raise RuntimeError("create failed after")
        return rule

    def remove_rule(self, store, name):
        if self.remove_fails:
            raise RuntimeError("remove failed")
        self.removed.append((store, name))
        if store == "PersistentStore":
            self.persistent.pop(name, None)
            if not self.residue_after_remove:
                self.active.pop(name, None)


def _shape_ok(rule):
    return (
        rule["name"] == RULE_NAME
        and rule["display"] == DISPLAY_NAME
        and rule["description"] == DESCRIPTION
        and rule["direction"] == "Inbound"
        and rule["action"] == "Block"
        and rule["enabled"] == "True"
        and rule["profile"] == "Any"
        and rule["protocol"] in ("UDP", "17")
        and rule["local_port"] == 37016
        and rule["remote_port"] == "Any"
        and rule["remote"] == list(ADDRESSES)
        and rule["local"] == "Any"
        and rule["program"] == "Any"
        and rule["service"] == "Any"
        and rule["iface"] == "Any"
        and rule["iftype"] == "Any"
    )


def run_sim(fw, deadline=60):
    start = fw.clock
    result = "failed"
    reason = "none"
    cleanup = "not_run"
    residue = "unknown"
    create_started = False

    def check_deadline():
        if fw.clock - start > deadline:
            raise Timeout()

    try:
        try:
            udp = fw.get_udp(37016)
        except Exception:
            reason = "port_check_failed"
            raise Abort()
        if udp:
            reason = "port_in_use"
            raise Abort()
        if len(ADDRESSES) != 136 or any(
            item.lower() == "any" or item.startswith("127.") or item == "::1"
            for item in ADDRESSES
        ):
            reason = "address_list_invalid"
            raise Abort()
        try:
            profiles_p = fw.get_profiles("PersistentStore")
            profiles_a = fw.get_profiles("ActiveStore")
        except Exception:
            reason = "policy_unavailable"
            raise Abort()
        if len(profiles_p) != 3 or len(profiles_a) != 3:
            reason = "policy_unavailable"
            raise Abort()
        try:
            all_persistent = fw.get_rules("PersistentStore")
            all_active = fw.get_rules("ActiveStore")
        except Exception:
            reason = "rule_query_failed"
            raise Abort()
        if any(row["name"] == RULE_NAME for row in all_persistent + all_active):
            reason = "name_conflict"
            raise Abort()
        if any(
            row["display"].startswith(
                "Project Pilot temporary 37016 inbound block"
            )
            for row in all_persistent + all_active
        ):
            reason = "residue_found"
            raise Abort()
        check_deadline()

        create_started = True
        try:
            fw.create_rule()
        except Exception:
            reason = "create_failed"
            raise Abort()
        check_deadline()
        try:
            persistent = fw.get_rules("PersistentStore", name=RULE_NAME)
            active = fw.get_rules("ActiveStore", name=RULE_NAME)
        except Exception:
            reason = "rule_query_failed"
            raise Abort()
        if len(persistent) != 1 or len(active) != 1:
            reason = "store_mismatch"
            raise Abort()
        if not _shape_ok(persistent[0]):
            reason = "rule_mismatch"
            raise Abort()
        if not _shape_ok(active[0]):
            reason = "effective_rule_mismatch"
            raise Abort()
        check_deadline()
        result = "ok"
    except Timeout:
        result = "aborted"
        reason = "timeout"
    except Abort:
        result = "aborted"
    except Exception:
        result = "aborted"
        reason = "unexpected_failure"
    finally:
        try:
            persistent = fw.get_rules("PersistentStore", name=RULE_NAME)
            active = fw.get_rules("ActiveStore", name=RULE_NAME)
        except Exception:
            cleanup = "cleanup_query_failed"
            residue = "unknown"
            persistent = None
        if persistent is not None:
            try:
                if not create_started:
                    if not persistent and not active:
                        cleanup = "nothing_to_remove"
                        residue = "false"
                    else:
                        cleanup = "not_created"
                        residue = "unknown"
                elif len(persistent) == 0:
                    cleanup = "persistent_missing"
                    residue = "unknown"
                elif len(persistent) > 1:
                    cleanup = "persistent_duplicate"
                    residue = "unknown"
                elif not _shape_ok(persistent[0]):
                    cleanup = "persistent_mismatch"
                    residue = "unknown"
                else:
                    fw.remove_rule("PersistentStore", RULE_NAME)
                    try:
                        left_p = fw.get_rules("PersistentStore", name=RULE_NAME)
                        left_a = fw.get_rules("ActiveStore", name=RULE_NAME)
                    except Exception:
                        cleanup = "residue_query_failed"
                        residue = "unknown"
                        left_p = None
                    if left_p is not None:
                        if not left_p and not left_a:
                            cleanup = "ok"
                            residue = "false"
                        else:
                            cleanup = "residue"
                            residue = "true"
            except Exception:
                cleanup = "cleanup_failed"
                residue = "unknown"

    if result == "ok" and cleanup not in ("ok", "nothing_to_remove"):
        result = "cleanup_failed"
    return {
        "status": result,
        "reason": reason,
        "cleanup": cleanup,
        "residue": residue,
    }
