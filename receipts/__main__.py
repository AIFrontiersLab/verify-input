"""Run a batch against a local synthetic receipt archive."""
import argparse
import json
from pathlib import Path
import sys

from .agent import reconcile
from .documents import ContractError, read_document
from .tool import Archive

ROOT = Path(__file__).resolve().parents[1]


def summary(report):
    events = report["events"]
    for event in events:
        key = event.get("key", "-")
        print(f"{event['row']} {event['status']} {key} | {event['reason']}")
    print(f"rows={len(events)} calls={report['calls']} matched={report['matched']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requests", type=Path, help="JSON array of expense claims")
    parser.add_argument("--archive", type=Path, default=ROOT / "fixtures/archive.json")
    parser.add_argument("--json", action="store_true", help="include evidence and SHA-256 hashes")
    args = parser.parse_args()
    try:
        sources = {
            "policy": read_document(ROOT / "policy.json"),
            "requests": read_document(args.requests),
            "archive": read_document(args.archive),
        }
        archive = Archive(sources["archive"].data)
        report = reconcile(sources["requests"].data, sources["policy"].data, archive)
    except ContractError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report["sha256"] = {name: source.sha256 for name, source in sources.items()}
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        summary(report)
    return 0 if report["matched"] == len(report["events"]) else 1


if __name__ == "__main__":
    sys.exit(main())
