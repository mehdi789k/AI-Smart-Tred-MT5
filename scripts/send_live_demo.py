"""Send one manual live/demo order through the existing gated execution path.

Default is a read-only dry run. A real send requires BOTH:
  --send-one --confirm DEMO-LIVE
and an active approval whose account/server/connection/policy hash matches the
requested policy. This script never bypasses approval/kill switch/policy and
never retries a timeout; it prints the result and any positions, leaving the
manual close/flat step to the operator.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - Windows-only package
    mt5 = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.adapters.mt5_live import MT5Live  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.execution.reconcile import kill_switch_active  # noqa: E402
from app.models import LiveApproval  # noqa: E402
from app.services.risk.approval_cli import (  # noqa: E402
    ApprovalPolicyInput,
    get_symbol_settings,
    preview_approval,
)
from app.services.risk.approvals import (  # noqa: E402
    LiveGateError,
    execute_live_order,
)
from app.services.risk.execution_gate import ExecutionContext  # noqa: E402


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def _volume_ok(volume: float, minimum: float, maximum: float, step: float) -> bool:
    if volume <= 0:
        return False
    if volume < minimum or volume > maximum:
        return False
    if step > 0:
        steps = volume / step
        return math.isclose(steps, round(steps), rel_tol=0, abs_tol=1e-9)
    return True


def _live_config_error(settings: Settings) -> str | None:
    if settings.paper_only:
        return "paper_only"
    if not settings.live_demo:
        return "live_demo_disabled"
    if not settings.live_approval_enabled:
        return "approval_disabled"
    if settings.live_shadow:
        return "shadow_mode"
    return None


def _build_policy(settings: Any, args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    payload, policy_hash = preview_approval(
        settings,
        ApprovalPolicyInput(
            magic=args.magic,
            side=args.side,
            request_id=args.request_id,
            contract_size=args.contract_size,
            volume_min=args.volume_min,
            volume_max=args.volume_max,
            volume_step=args.volume_step,
            max_hold_seconds=args.max_hold_seconds,
        ),
    )
    return payload, policy_hash


def _active_approval(
    db: Any,
    *,
    args: argparse.Namespace,
    policy_hash: str,
) -> LiveApproval:
    approval = db.get(LiveApproval, args.approval_id)
    if approval is None or not approval.active:
        raise LiveGateError("no_active_approval", "approval is missing or inactive")
    if str(approval.account) != str(args.account):
        raise LiveGateError("account_mismatch", "approval account does not match")
    if str(approval.server) != str(args.server):
        raise LiveGateError("server_mismatch", "approval server does not match")
    if str(approval.connection_id or "") != str(args.connection_id):
        raise LiveGateError("connection_mismatch", "approval connection does not match")
    if approval.policy_hash != policy_hash:
        raise LiveGateError("policy_mismatch", "approval policy hash does not match")
    return approval


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send one manual live/demo order (dry-run by default)"
    )
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--side", choices=("buy", "sell"), required=True)
    parser.add_argument("--volume", type=float, required=True)
    parser.add_argument("--sl", type=float, required=True)
    parser.add_argument("--tp", type=float, required=True)
    parser.add_argument(
        "--price", type=float, default=None, help="override entry price for dry-run/validation"
    )
    parser.add_argument("--strategy-id", type=int, default=0)
    parser.add_argument("--account", required=True)
    parser.add_argument("--server", required=True)
    parser.add_argument("--connection-id", required=True)
    parser.add_argument("--approval-id", type=int, required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument("--magic", type=int, default=20261218)
    parser.add_argument("--contract-size", type=float, required=True)
    parser.add_argument("--volume-min", type=float, required=True)
    parser.add_argument("--volume-max", type=float, required=True)
    parser.add_argument("--volume-step", type=float, required=True)
    parser.add_argument("--max-hold-seconds", type=int, required=True)
    parser.add_argument(
        "--send-one", action="store_true", help="send; requires --confirm DEMO-LIVE"
    )
    parser.add_argument("--dry-run", action="store_true", help="explicit read-only plan (default)")
    parser.add_argument(
        "--confirm", default=None, help="required exactly DEMO-LIVE with --send-one"
    )
    args = parser.parse_args(argv)
    if args.send_one and args.dry_run:
        parser.error("--send-one and --dry-run are mutually exclusive")
    if args.send_one and args.confirm != "DEMO-LIVE":
        parser.error("--send-one requires --confirm DEMO-LIVE")
    if not _volume_ok(args.volume, args.volume_min, args.volume_max, args.volume_step):
        parser.error("volume must be positive and within limits/step")
    return args


def main(
    argv: list[str] | None = None,
    *,
    session_factory: Any | None = None,
) -> int:
    args = _parse_args(argv)
    if args.send_one:
        config_error = _live_config_error(get_settings())
        if config_error is not None:
            _print(
                {
                    "status": "denied",
                    "code": config_error,
                    "message": f"live config blocked send: {config_error}",
                    "written": False,
                }
            )
            return 2
    session_factory = session_factory or SessionLocal
    db = session_factory()
    try:
        settings = get_symbol_settings(db, args.symbol)
        if not settings.is_enabled:
            _print(
                {
                    "status": "error",
                    "code": "symbol_disabled",
                    "message": "symbol settings are disabled",
                }
            )
            return 2
        if settings.order_type != "market":
            _print({"status": "error", "code": "pending_not_supported", "message": "market only"})
            return 2

        payload, policy_hash = _build_policy(settings, args)
        approval = _active_approval(db, args=args, policy_hash=policy_hash)
        common = {
            "symbol": args.symbol,
            "side": args.side,
            "volume": args.volume,
            "stop_loss": args.sl,
            "take_profit": args.tp,
            "price": args.price,
            "approval_id": approval.id,
            "policy_hash": policy_hash,
            "connection_id": approval.connection_id,
            "account": str(approval.account),
            "server": str(approval.server),
        }

        if not args.send_one:
            _print(
                {
                    "status": "dry_run",
                    "written": False,
                    "send_requires": "--send-one --confirm DEMO-LIVE",
                    **common,
                }
            )
            return 0

        broker = MT5Live()
        if not broker.initialize():
            _print(
                {
                    "status": "error",
                    "code": "mt5_unavailable",
                    "message": "MT5 terminal/account unavailable",
                }
            )
            return 2
        if broker.connection_fingerprint() != approval.connection_id:
            _print(
                {
                    "status": "error",
                    "code": "connection_mismatch",
                    "message": "terminal/connection differs from approval",
                }
            )
            return 2
        account = broker.account()
        if account is None:
            _print(
                {
                    "status": "error",
                    "code": "account_unavailable",
                    "message": "broker account unavailable",
                }
            )
            return 2
        if str(account.login) != str(args.account) or str(account.server) != str(args.server):
            _print(
                {
                    "status": "error",
                    "code": "account_mismatch",
                    "message": "broker account/server differs from approval",
                }
            )
            return 2

        price = args.price
        if price is None:
            tick_fn = getattr(mt5, "symbol_info_tick", None)
            if tick_fn is None:
                _print(
                    {
                        "status": "error",
                        "code": "no_tick_api",
                        "message": "broker tick API unavailable",
                    }
                )
                return 2
            tick = tick_fn(args.symbol)
            if tick is None:
                _print({"status": "error", "code": "no_tick", "message": "no current tick"})
                return 2
            price = float(tick.ask if args.side == "buy" else tick.bid)
        if price <= 0:
            _print(
                {"status": "error", "code": "invalid_price", "message": "price must be positive"}
            )
            return 2

        context = ExecutionContext(
            account=str(account.login),
            server=str(account.server),
            mode="live",
            kill_switch_active=kill_switch_active(db),
            approval=None,
            symbol=args.symbol,
            strategy_id=args.strategy_id,
            volume=args.volume,
            price=price,
            stop_loss=args.sl,
            take_profit=args.tp,
            side=args.side,
            connection_id=approval.connection_id,
            policy_hash=policy_hash,
        )
        result = execute_live_order(db, context=context, settings=payload, broker=broker)
        positions = broker.positions(args.symbol)
        _print(
            {
                "status": "sent" if result.approved else "rejected",
                "written": True,
                "order_id": result.order_id,
                "approval_id": result.approval_id,
                "broker_ticket": result.broker_ticket,
                "deal_id": result.deal_id,
                "volume_filled": result.volume_filled,
                "message": result.message,
                "positions": [
                    {
                        "ticket": position.ticket,
                        "symbol": position.symbol,
                        "volume": position.volume,
                        "open_price": position.open_price,
                        "current_price": position.current_price,
                    }
                    for position in positions
                ],
                "manual_close_required": True,
                **common,
            }
        )
        return 0 if result.approved else 2
    except LiveGateError as exc:
        _print({"status": "denied", "code": exc.code, "message": str(exc), "written": False})
        return 2
    except Exception as exc:  # noqa: BLE001 - CLI should fail closed with a clear code
        _print({"status": "error", "code": "internal_error", "message": str(exc), "written": False})
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
