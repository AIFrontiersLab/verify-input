import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from receipts.agent import reconcile
from receipts.contracts import Lookup, Receipt
from receipts.documents import ContractError
from receipts.tool import Archive, ReceiptTool

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "policy.json").read_text())
CLAIM = {"input": "R-101", "currency": "USD", "cents": 1242}


class AgentTests(unittest.TestCase):
    def setUp(self):
        archive = Archive(json.loads((ROOT / "fixtures/archive.json").read_text()))
        self.tool = Mock(spec=ReceiptTool, wraps=archive)

    def test_guard_precedes_claim_validation(self):
        requests = [{}] + [{"input": value} for value in
                           (None, False, 1, 1.5, [], {}, "", " \t\n", "\u2003")]
        report = reconcile(requests, POLICY, self.tool)
        for event in report["events"]:
            self.assertEqual(event["status"], "blocked")
            self.assertEqual(event["next"], "request missing input")
            self.assertFalse(event["called"])
        self.tool.lookup.assert_not_called()

    def test_invalid_claims_never_reach_tool(self):
        changes = [{"cents": v} for v in (True, 0, -1, 100000001, "1242", 1242.0)]
        changes += [{"currency": "GBP"}, {"input": "../R-101"}, {"other": 1}]
        report = reconcile([dict(CLAIM, **change) for change in changes], POLICY, self.tool)
        for event in report["events"]:
            self.assertEqual((event["decision"], event["status"]), ("allow", "invalid"))
        self.tool.lookup.assert_not_called()

    def test_trimmed_key_and_negative_delta(self):
        report = reconcile([dict(CLAIM, input=" R-101\n", cents=1200)], POLICY, self.tool)
        self.tool.lookup.assert_called_once_with(Lookup("R-101"))
        self.assertEqual(report["events"][0]["delta_cents"], -42)

    def test_untrusted_results_do_not_match(self):
        for response in (None, Receipt("R-102", "Shop", "USD", 1242),
                         Receipt("R-101", " ", "USD", 1242),
                         Receipt("R-101", "Shop", "USD", True)):
            with self.subTest(response=response):
                self.tool.lookup.return_value = response
                event = reconcile([CLAIM], POLICY, self.tool)["events"][0]
                self.assertEqual(event["status"], "error")
                self.assertNotIn("receipt", event)

    def test_changed_guard_stops_processing(self):
        with self.assertRaisesRegex(ContractError, "policy"):
            reconcile([CLAIM], dict(POLICY, guard="version"), self.tool)
        self.tool.lookup.assert_not_called()
