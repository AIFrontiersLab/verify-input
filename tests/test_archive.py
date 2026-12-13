import unittest

from receipts.contracts import Lookup
from receipts.documents import ContractError
from receipts.tool import Archive, ToolError

ROW = dict(key="R-100", merchant="Paper Mill", currency="EUR", items=[30, 60], tax=10, total=100)


class ArchiveTests(unittest.TestCase):
    def test_duplicate_key_is_ambiguous(self):
        with self.assertRaisesRegex(ContractError, "row 2: duplicate"):
            Archive([ROW, dict(ROW, merchant="Other")])

    def test_reject_invalid_evidence(self):
        for change in ({"items": []}, {"items": [True, 89]}, {"tax": -1, "total": 89},
                       {"total": 100.0}, {"currency": "eur"}, {"tip": 10}, {"key": "R-１２３"}):
            with self.subTest(change=change), self.assertRaises(ContractError):
                Archive([dict(ROW, **change)])

    def test_unknown_key(self):
        with self.assertRaises(ToolError):
            Archive([ROW]).lookup(Lookup("R-999"))
