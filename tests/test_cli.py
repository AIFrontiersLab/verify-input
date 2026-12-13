import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    return subprocess.run([sys.executable, "-B", "-m", "receipts", *args],
                          cwd=ROOT, capture_output=True, text=True)


class CommandTests(unittest.TestCase):
    def test_mixed_report_and_provenance(self):
        result = run_cli("fixtures/inbox.json", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual((report["calls"], report["matched"]), (4, 1))
        events = report["events"]
        self.assertEqual([e["status"] for e in events],
                         ["matched", "blocked", "review", "review", "error", "blocked", "invalid"])
        self.assertEqual(events[0]["receipt"]["merchant"], "Juniper Stationery")
        self.assertNotIn("delta_cents", events[2])
        self.assertEqual(events[3]["delta_cents"], 50)
        self.assertTrue(events[4]["called"])
        for name, path in (("policy", "policy.json"), ("requests", "fixtures/inbox.json"),
                           ("archive", "fixtures/archive.json")):
            self.assertEqual(report["sha256"][name], hashlib.sha256((ROOT / path).read_bytes()).hexdigest())

    def test_success(self):
        result = run_cli("fixtures/corrected.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith("rows=3 calls=3 matched=3\n"))

    def test_bad_archive(self):
        result = run_cli("fixtures/inbox.json", "--archive", "fixtures/bad-total.json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("archive row 1: items plus tax differ from total", result.stderr)

    def test_bad_documents_and_missing_path(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "batch.json"
            for raw in (None, b"[", b"{}", b"[]", b"\xff", b"[NaN]", b'[{"input":1,"input":2}]'):
                with self.subTest(raw=raw):
                    if raw is not None:
                        path.write_bytes(raw)
                    result = run_cli(path)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertTrue(result.stderr.startswith("error: "))

    def test_row_failure_does_not_cancel_later_lookup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "batch.json"
            path.write_text('[null,{"input":2.5},{"input":"R-101","currency":"USD","cents":1242}]')
            result = run_cli(path)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.splitlines(), [
                "1 invalid - | expected request object",
                "2 blocked - | request missing input",
                "3 matched R-101 | amount and currency agree",
                "rows=3 calls=1 matched=1",
            ])
