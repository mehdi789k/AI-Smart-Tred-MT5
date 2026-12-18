#!/usr/bin/env python
"""Resolve live/demo orders and trades against broker state (read-only).

This command never sends an order. It reads positions/orders/history and updates
the live ledger/reconciliation rows. Use --all for the periodic/manual job, or
one --order-id/--trade-id. --actor/--reason are required for the audit trail.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.adapters.mt5_live import MT5Live  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.services.live_resolution import (  # noqa: E402
    resolve_live_order,
    resolve_live_state,
    resolve_live_trade,
)

UNRESOLVED = {"unknown", "pending_unknown", "ambiguous", "open_partial", "error"}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Resolve live/demo ledger state (no sends)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--all", action="store_true", help="resolve all unknown/sent orders and open trades"
    )
    mode.add_argument("--order-id", type=int, help="resolve one live order")
    mode.add_argument("--trade-id", type=int, help="resolve one live trade")
    parser.add_argument("--actor", required=True, help="audit actor (e.g. desk)")
    parser.add_argument("--reason", required=True, help="resolution reason/context")
    return parser


def _json_result(result) -> dict:
    return asdict(result)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    broker = MT5Live()
    if not broker.initialize():
        print(
            json.dumps(
                {
                    "status": "error",
                    "reason": "mt5_unavailable",
                    "message": broker.last_error(),
                },
                ensure_ascii=False,
            )
        )
        return 2
    db = SessionLocal()
    try:
        if args.order_id is not None:
            result = resolve_live_order(
                db,
                order_id=args.order_id,
                broker=broker,
                actor=args.actor,
                reason=args.reason,
            )
            payload = {"target": "order", "result": _json_result(result)}
            ok = result.action not in UNRESOLVED
        elif args.trade_id is not None:
            result = resolve_live_trade(
                db,
                trade_id=args.trade_id,
                broker=broker,
                actor=args.actor,
                reason=args.reason,
            )
            payload = {"target": "trade", "result": _json_result(result)}
            ok = result.action not in UNRESOLVED
        else:
            summary = resolve_live_state(
                db,
                broker=broker,
                actor=args.actor,
                reason=args.reason,
            )
            payload = {
                "target": "all",
                "orders": summary["orders"],
                "trades": summary["trades"],
                "errors": summary["errors"],
                "details": [asdict(item) for item in summary["details"]],
            }
            ok = summary["errors"] == 0 and not any(
                item.action in UNRESOLVED for item in summary["details"]
            )
        print(json.dumps(payload, ensure_ascii=False, default=str))
        return 0 if ok else 2
    except Exception as exc:
        print(
            json.dumps(
                {"status": "error", "reason": type(exc).__name__, "message": str(exc)},
                ensure_ascii=False,
            )
        )
        return 2
    finally:
        db.close()
        broker.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
