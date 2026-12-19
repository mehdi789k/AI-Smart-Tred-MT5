"""Evaluate a shadow/manual/tiny-auto acceptance evidence bundle.

Usage:
    python scripts/acceptance_report.py --evidence path/to/evidence.json

Exit codes: 0 = PASS, 2 = HOLD/NO_GO. The script never changes arm, kill,
trading, or database state; it only evaluates the supplied evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.acceptance import evaluate_acceptance  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acceptance evidence evaluator")
    parser.add_argument("--evidence", required=True, help="JSON evidence bundle")
    parser.add_argument("--output", help="optional path for the JSON report")
    args = parser.parse_args(argv)
    evidence_path = Path(args.evidence)
    if not evidence_path.exists():
        print(f"error=evidence not found: {evidence_path}")
        return 2
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error=invalid evidence: {exc}")
        return 2
    if not isinstance(evidence, dict):
        print("error=evidence must be a JSON object")
        return 2
    report = evaluate_acceptance(evidence)
    payload = report.to_dict()
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.output:
        Path(args.output).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0 if report.status == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())