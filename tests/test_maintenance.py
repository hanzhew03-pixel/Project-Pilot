"""Protect the archive, documentation entry points and D-018 mailbox."""
import hashlib
import json
from pathlib import Path
import re
import unittest

from tools.regression import GROUPS, STDLIB_GROUPS, groups_for

ROOT = Path(__file__).resolve().parents[1]


class MaintenanceTests(unittest.TestCase):
    def test_history_integrity(self):
        manifests = list((ROOT / "history").glob("*/manifest.json"))
        self.assertTrue(manifests)
        for path in manifests:
            manifest = json.loads(path.read_text(encoding="utf-8"))
            self.assertRegex(manifest["commit"], r"^[a-f0-9]{40}$")
            self.assertTrue(manifest["files"])
            for name, digest in manifest["files"].items():
                data = (path.parent / name).read_bytes().replace(b"\r\n", b"\n")
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)

    def test_entry_links(self):
        for name in ("README.md", "SESSION_HANDOFF.md", "HANDOFF.md", "TASKS.md",
                     "PROGRESS.md", "tools/README.md", "docs/README.md", "docs/PHYSICS.md", "docs/COLLABORATION.md", "history/README.md"):
            path = ROOT / name
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if not target.startswith(("https://", "#")):
                    self.assertTrue((path.parent / target.split("#")[0]).exists(), (name, target))

    def test_mailbox_sequence(self):
        box = ROOT / "communication"
        state = json.loads((box / "STATUS.json").read_text(encoding="utf-8"))
        header = (box / "TO_DEEPSEEK.md").read_text(encoding="utf-8").splitlines()[0]
        marker, seq, request = header.split()
        self.assertEqual(marker, "#")
        self.assertEqual(request, state["request"])
        self.assertIn(int(seq) - state["received"], (0, 1))
        if state["state"] in ("done", "blocked"):
            self.assertEqual(int(seq), state["received"])

    def test_suites(self):
        names = " ".join(GROUPS.values()).split()
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertTrue((ROOT / "tests" / f"test_{name}.py").is_file(), name)

    def test_stdlib_core_groups(self):
        self.assertNotIn("training", STDLIB_GROUPS)
        self.assertTrue(set(STDLIB_GROUPS).issubset(GROUPS))
        self.assertIn("tooling", STDLIB_GROUPS)
        self.assertEqual(groups_for("core"), list(STDLIB_GROUPS))
        self.assertEqual(groups_for("all"), list(GROUPS))
        self.assertEqual(groups_for("training"), ["training"])
