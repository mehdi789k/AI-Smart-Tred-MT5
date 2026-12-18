"""Issue or revoke a live/demo approval for the connected broker account.

Examples:
    python scripts/approve_live.py --symbol EURUSD --account 91570948 \
        --server SRV-1 --connection-id <fingerprint> \
        --contract-size 100000 --volume-min 0.01 --volume-max 10 \
        --volume-step 0.01 --max-hold-seconds 3600 \
        --actor me --reason "demo validation"

    python scripts/approve_live.py --symbol EURUSD --dry-run ...

The dry run prints the exact account/server/connection/policy hash and writes
nothing. Revocation requires the approval id and an actor/reason.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.db import SessionLocal  # noqa: E402
from app.services.risk.approval_cli import (  # noqa: E402
    ApprovalCliError,
    ApprovalPolicyInput,
    create_approval,
    get_symbol_settings,
    preview_approval,
    revoke_approval_by_id,
)


def _build_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Approve/revoke a live demo order policy")
    parser.add_argument("--symbol", help="MT5 symbol, e.g. EURUSD (required unless --revoke)")
    parser.add_argument("--account", help="broker login/account (required unless --revoke)")
    parser.add_argument("--server", help="broker server (required unless --revoke)")
    parser.add_argument(
        "--connection-id", help="terminal/connection fingerprint (required unless --revoke)"
    )
    parser.add_argument("--contract-size", type=float, help="broker contract size")
    parser.add_argument("--volume-min", type=float, help="broker minimum volume")
    parser.add_argument("--volume-max", type=float, help="broker maximum volume")
    parser.add_argument("--volume-step", type=float, help="broker volume step")
    parser.add_argument("--max-hold-seconds", type=int, help="maximum hold in seconds")
    parser.add_argument("--magic", type=int, default=20261218)
    parser.add_argument("--side", choices=("buy", "sell"), default="buy")
    parser.add_argument("--request-id", default=None)
    parser.add_argument("--actor", required=True, help="human/operator identity")
    parser.add_argument("--reason", required=True, help="why this approval exists")
    parser.add_argument("--revoke", type=int, metavar="APPROVAL_ID", help="revoke an approval")
    parser.add_argument("--dry-run", action="store_true", help="print the binding, write nothing")
    parser.add_argument("--json", action="store_true", help="emit JSON only")
    args = parser.parse_args(argv)
    if args.revoke is None:
        missing = [
            flag
            for flag, value in (
                ("--symbol", args.symbol),
                ("--account", args.account),
                ("--server", args.server),
                ("--connection-id", args.connection_id),
                ("--contract-size", args.contract_size),
                ("--volume-min", args.volume_min),
                ("--volume-max", args.volume_max),
                ("--volume-step", args.volume_step),
                ("--max-hold-seconds", args.max_hold_seconds),
            )
            if value is None
        ]
        if missing:
            parser.error("missing required options: " + ", ".join(missing))
    return args


def _default_request_id(symbol: str, side: str) -> str:
    return f"cli-{symbol}-{side}"[:64]


def main(argv: list[str] | None = None, *, session_factory=SessionLocal) -> int:
    args = _build_args(argv)
    request_id = args.request_id or _default_request_id(args.symbol, args.side)
    policy = ApprovalPolicyInput(
        magic=args.magic,
        side=args.side,
        request_id=request_id,
        contract_size=args.contract_size,
        volume_min=args.volume_min,
        volume_max=args.volume_max,
        volume_step=args.volume_step,
        max_hold_seconds=args.max_hold_seconds,
    )
    db = session_factory()
    try:
        if args.revoke is not None:
            if not revoke_approval_by_id(
                db,
                args.revoke,
                actor=args.actor,
                reason=args.reason,
            ):
                _print(
                    {"status": "error", "code": "approval_not_found", "approval_id": args.revoke},
                    args.json,
                )
                return 2
            _print(
                {
                    "status": "revoked",
                    "approval_id": args.revoke,
                    "actor": args.actor,
                    "reason": args.reason,
                },
                args.json,
            )
            return 0

        settings = get_symbol_settings(db, args.symbol)
        _, policy_hash = preview_approval(settings, policy)
        if args.dry_run:
            _print(
                {
                    "status": "dry_run",
                    "symbol": args.symbol,
                    "account": args.account,
                    "server": args.server,
                    "connection_id": args.connection_id,
                    "policy_hash": policy_hash,
                    "magic": args.magic,
                    "side": args.side,
                    "request_id": request_id,
                    "limits": {
                        "contract_size": args.contract_size,
                        "volume_min": args.volume_min,
                        "volume_max": args.volume_max,
                        "volume_step": args.volume_step,
                    },
                    "max_hold_seconds": args.max_hold_seconds,
                    "written": False,
                },
                args.json,
            )
            return 0

        result = create_approval(
            db,
            settings,
            policy,
            account=args.account,
            server=args.server,
            connection_id=args.connection_id,
            actor=args.actor,
            reason=args.reason,
        )
        _print(
            {
                "status": "ok",
                "approval_id": result.approval_id,
                "policy_hash": result.policy_hash,
                "created": result.created,
                "message": result.message,
                "symbol": args.symbol,
                "account": args.account,
                "server": args.server,
                "connection_id": args.connection_id,
                "magic": args.magic,
                "side": args.side,
                "written": True,
            },
            args.json,
        )
        return 0
    except ApprovalCliError as exc:
        _print({"status": "error", "code": exc.code, "message": str(exc)}, args.json)
        return 2
    finally:
        db.close()


def _print(payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, default=str))
        return
    print(json.dumps(payload, ensure_ascii=False, default=str, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
