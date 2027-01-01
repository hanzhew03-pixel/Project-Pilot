import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.collaboration import catalog_with_legacy, inspect, mailbox, render, transition
from tools.mailbox import ROOT, STATUS, INBOX, OUTBOX
from tools.report_check import Invalid, report, comparisons

ITEM = dict(kind="comparison", request="R-004-80", instruction=95, checkpoint=1,
            revision="55941a1", samples=4, independent=False, tests=[8, 8],
            issue="none", errors={"speed_mae": [4, 1]})


def markdown(**updates):
    return "# 057 · 合成测试\n\n```pilot-json\n" + json.dumps(ITEM | updates) + "\n```\n"


class ReportChecks(unittest.TestCase):
    def test_056_rows_and_rounding(self):
        text = (ROOT / "reports/056_jump_compare.md").read_text(encoding="utf-8")
        data = report(56, text)
        self.assertEqual([round(r["reduction_pct"], 2) for r in comparisons(data["errors"])],
                         [94.68, 93.42, 99.36])
        for bad in (text.replace("22.932843", "24"), text.replace("1.213175", "9"),
                    text.replace("| 3 | candidate", "| 2 | candidate")):
            with self.assertRaises(Invalid):
                report(56, bad)

    def test_json(self):
        self.assertEqual(report(57, markdown()), ITEM)
        for bad in (markdown(samples=True), markdown(revision="latest"), markdown(issue=""),
                    markdown(tests=[3, 2]), markdown(errors={}), markdown(samples=-1),
                    markdown(kind="training"), markdown(independent="no"),
                    markdown(errors={"x": [1, float("nan")]}), markdown(errors={"x": [1, -1]}),
                    markdown(errors={"x": [1]}), markdown(errors={"bad|key": [1, 2]}),
                    markdown() + markdown(), markdown().replace('"samples"', '"samples":1,"samples"'),
                    markdown().replace("057", "058"), "# 057"):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                report(57, bad)
        self.assertEqual(report(57, markdown(kind="training", seed=0, steps=2))["steps"], 2)
        self.assertEqual(report(57, markdown(kind="blocked", samples=0, issue="timeout",
                                             tests=[0, 0], errors={}))["samples"], 0)

    def test_zero_baseline(self):
        row, = comparisons({"x": [0, 2]})
        self.assertIsNone(row["reduction_pct"])
        self.assertTrue(row["worse"])


class LegacyCatalogChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "reports").mkdir()
        (self.root / "communication").mkdir()
        path = "reports/056_jump_compare.md"
        (self.root / path).write_bytes((ROOT / path).read_bytes())

    def write_reports(self, stop=112, skip=()):
        for num in range(57, stop + 1):
            if num in skip:
                continue
            if num in (112, 113, 114, 115, 116, 117, 118):
                text = f"# {num} synthetic legacy report\n"
            else:
                text = markdown().replace("# 057", f"# {num:03d}")
            (self.root / f"reports/{num:03d}_synthetic.md").write_text(text, encoding="utf-8")

    def inspect_root(self):
        body = "# 95 R-004-80\n离线测试"
        (self.root / INBOX).write_text(body, encoding="utf-8")
        state = dict(request="R-004-80", received=95, checkpoint=1, state="done", holds=["R-004-60"])
        (self.root / STATUS).write_text(json.dumps(state), encoding="utf-8")
        ack = "- R-004-80 已收到指令 95，来源 " + "a" * 40 + "，尚未执行。\n"
        feedback = "- R-004-80 checkpoint 1（报告 111）\n"
        (self.root / OUTBOX).write_text(ack + feedback, encoding="utf-8")
        return inspect(self.root, base=None)

    def test_legacy_112_without_json_passes_with_warning(self):
        self.write_reports(112)
        found, legacy = catalog_with_legacy(self.root)
        self.assertNotIn(112, found)
        self.assertEqual(legacy, [112])
        data = self.inspect_root()
        self.assertIn("历史报告 112 无 pilot-json（显式豁免，未补造数据）", data["warnings"])
        self.assertIn("历史报告 112 无 pilot-json（显式豁免，未补造数据）", render(data))

    def test_legacy_112_wrong_title_still_fails(self):
        self.write_reports(112)
        (self.root / "reports/112_synthetic.md").write_text("# Wrong title\n", encoding="utf-8")
        with self.assertRaises(Invalid):
            catalog_with_legacy(self.root)

    def test_118_without_json_still_fails(self):
        self.write_reports(118)
        with self.assertRaises(Invalid):
            catalog_with_legacy(self.root)

    def test_missing_115_still_fails(self):
        self.write_reports(116, skip={115})
        with self.assertRaises(Invalid):
            catalog_with_legacy(self.root)


class CommunicationChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "reports").mkdir()
        (self.root / "communication").mkdir()
        path = "reports/056_jump_compare.md"
        (self.root / path).write_bytes((ROOT / path).read_bytes())
        self.body = "# 95 R-004-80\n离线测试"
        (self.root / INBOX).write_text(self.body, encoding="utf-8")
        self.ack = "- R-004-80 已收到指令 95，来源 " + "a"*40 + "，尚未执行。\n"
        self.feedback = "- R-004-80 checkpoint 1（报告 057）\n"
        self.write()

    def write(self, state="done", seq=95, cp=1, out=None):
        s = dict(request="R-004-80", received=seq, checkpoint=cp, state=state, holds=["R-004-60"])
        (self.root / STATUS).write_text(json.dumps(s), encoding="utf-8")
        (self.root / OUTBOX).write_text(self.ack+self.feedback if out is None else out,
                                        encoding="utf-8")
        return mailbox(json.dumps(s), self.body)

    def check(self):
        return inspect(self.root, base=None)

    def test_completed_and_alerts(self):
        (self.root / "reports/057_result.md").write_text(markdown(
            tests=[7, 8], issue="mismatch", errors={"speed_mae": [1, 2]}), encoding="utf-8")
        summary = render(self.check())
        for expected in ("误差增大", "缺独立验证", "未全部通过", "运行异常", "-100.00%"):
            self.assertIn(expected, summary)
        self.write(out=self.ack+self.ack+self.feedback)
        with self.assertRaises(Invalid):
            self.check()
        self.write(out=self.ack+"- R-004-80 checkpoint 1（报告 058）")
        with self.assertRaises(Invalid):
            self.check()

    def test_pending_ack_and_stop(self):
        pending = self.write("active", 94, 0, self.ack.replace("95，", "94，").replace("80 ", "79 "))
        self.assertTrue(self.check()["status"]["pending"])
        with self.assertRaises(Invalid):
            transition(pending, self.body, pending, self.body+"changed")
        acked = self.write("active", 95, 0, self.ack)
        self.assertEqual(transition(pending, self.body, acked, self.body), [])
        self.assertIn("上一批", render(self.check()))
        (self.root / "communication/REVIEW.md").write_text("已审至 " + "b"*40, encoding="utf-8")
        with patch("tools.collaboration.prior", return_value=(pending, self.body)), \
                patch("tools.collaboration.git", return_value=""):
            inspect(self.root)
        with self.assertRaises(Invalid):
            transition(acked, self.body, pending, self.body)
        (self.root / "communication/STOP.md").touch()
        with self.assertRaises(Invalid):
            self.check()

    def test_missing_report_and_duplicate(self):
        with self.assertRaises(Invalid):
            self.check()
        for key in ("a", "b"):
            (self.root / f"reports/057_{key}.md").write_text(markdown(), encoding="utf-8")
        with self.assertRaises(Invalid):
            self.check()

    def test_state_mismatch(self):
        for state, seq in (("done", 94), ("active", 93), ("blocked", 94), ("invalid", 95)):
            with self.assertRaises(Invalid):
                self.write(state, seq)
        self.write("active", 95, 0, "")
        with self.assertRaises(Invalid):
            self.check()
