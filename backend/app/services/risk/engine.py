"""Position sizing with broker contract size and explicit rejection reasons (P7-T1).

Sizing is based on the stop distance and contract size:
    risk = volume * stop_distance * contract_size
    margin = volume * price * contract_size * margin_rate
Volumes are rounded down to the broker step, clamped to [min, max], and every
rejection carries numeric details (computed volume, limits, risk/margin).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

REASON_OK = "ok"


@dataclass(frozen=True)
class SizeResult:
    accepted: bool
    volume: float
    risk_amount: float
    margin_required: float
    notional: float = 0.0
    reason: str | None = None
    code: str | None = None
    details: dict[str, float] = field(default_factory=dict)
    capped: bool = False
    mode: str = "risk"

    @property
    def ok(self) -> bool:
        return self.accepted


def _reject(
    code: str,
    reason: str,
    *,
    volume: float = 0.0,
    risk_amount: float = 0.0,
    margin_required: float = 0.0,
    notional: float = 0.0,
    details: dict[str, float] | None = None,
    mode: str = "risk",
) -> SizeResult:
    return SizeResult(
        accepted=False,
        volume=volume,
        risk_amount=risk_amount,
        margin_required=margin_required,
        notional=notional,
        reason=reason,
        code=code,
        details=details or {},
        mode=mode,
    )


def _floor_to_step(value: float, step: float) -> float:
    if step <= 0:
        return value
    return math.floor(value / step + 1e-12) * step


def size_trade(
    *,
    equity: float,
    price: float,
    stop_distance: float,
    contract_size: float,
    risk_percent: float | None = None,
    fixed_volume: float | None = None,
    volume_min: float = 0.01,
    volume_max: float = 100.0,
    volume_step: float = 0.01,
    margin_rate: float = 0.0,
    max_margin_usage_pct: float | None = None,
    max_position_notional: float | None = None,
    max_trade_risk_amount: float | None = None,
) -> SizeResult:
    """Size one trade and validate risk/margin/position limits.

    Provide either ``risk_percent`` (derive volume from the stop) or
    ``fixed_volume`` (use an explicit lot and compute its risk). Invalid
    inputs produce rejected results with numeric details instead of raising.
    """
    if equity <= 0:
        return _reject("invalid_equity", "equity must be positive", details={"equity": equity})
    if price <= 0:
        return _reject("invalid_price", "price must be positive", details={"price": price})
    if stop_distance <= 0:
        return _reject(
            "invalid_stop_distance",
            "stop_distance must be positive",
            details={"stop_distance": stop_distance},
        )
    if contract_size <= 0:
        return _reject(
            "invalid_contract_size",
            "contract_size must be positive",
            details={"contract_size": contract_size},
        )
    if volume_min <= 0 or volume_max < volume_min or volume_step <= 0:
        return _reject(
            "invalid_volume_limits",
            "volume limits/step are invalid",
            details={
                "volume_min": volume_min,
                "volume_max": volume_max,
                "volume_step": volume_step,
            },
        )
    if risk_percent is None and fixed_volume is None:
        return _reject(
            "missing_risk_inputs",
            "provide risk_percent or fixed_volume",
        )
    if risk_percent is not None and fixed_volume is not None:
        return _reject(
            "ambiguous_sizing",
            "provide either risk_percent or fixed_volume, not both",
        )
    if risk_percent is not None and (risk_percent < 0 or risk_percent > 100):
        return _reject(
            "invalid_risk_percent",
            "risk_percent must be between 0 and 100",
            details={"risk_percent": risk_percent},
        )

    mode = "fixed" if fixed_volume is not None else "risk"
    per_unit_loss = stop_distance * contract_size
    risk_value = risk_percent
    fixed_value = fixed_volume

    if fixed_value is not None:
        raw_volume = fixed_value
        target_risk = fixed_value * per_unit_loss
    else:
        assert risk_value is not None
        target_risk = equity * risk_value / 100.0
        if max_trade_risk_amount is not None:
            target_risk = min(target_risk, max_trade_risk_amount)
        raw_volume = target_risk / per_unit_loss

    if raw_volume <= 0:
        return _reject(
            "zero_risk_volume",
            "computed volume is zero",
            details={"target_risk": target_risk, "per_unit_loss": per_unit_loss},
            mode=mode,
        )

    raw_volume = _floor_to_step(raw_volume, volume_step)
    capped = False
    if raw_volume > volume_max:
        raw_volume = _floor_to_step(volume_max, volume_step)
        capped = True
    if raw_volume < volume_min:
        return _reject(
            "below_min_lot",
            "computed volume is below the broker minimum lot",
            volume=raw_volume,
            risk_amount=raw_volume * per_unit_loss,
            details={
                "computed_volume": raw_volume,
                "volume_min": volume_min,
                "volume_max": volume_max,
                "volume_step": volume_step,
                "target_risk": target_risk,
                "per_unit_loss": per_unit_loss,
                "risk_at_min_lot": volume_min * per_unit_loss,
            },
            mode=mode,
        )

    volume = raw_volume
    risk_amount = volume * per_unit_loss
    notional = volume * price * contract_size

    if max_position_notional is not None and notional > max_position_notional:
        return _reject(
            "max_notional",
            "position notional exceeds the configured maximum",
            volume=volume,
            risk_amount=risk_amount,
            notional=notional,
            details={
                "volume": volume,
                "notional": notional,
                "max_position_notional": max_position_notional,
            },
            mode=mode,
        )

    margin_required = notional * margin_rate
    if max_margin_usage_pct is not None:
        available_margin = equity * max_margin_usage_pct / 100.0
        if margin_required > available_margin:
            return _reject(
                "insufficient_margin",
                "required margin exceeds the available margin usage limit",
                volume=volume,
                risk_amount=risk_amount,
                margin_required=margin_required,
                details={
                    "volume": volume,
                    "notional": notional,
                    "margin_rate": margin_rate,
                    "margin_required": margin_required,
                    "margin_available": available_margin,
                    "equity": equity,
                    "max_margin_usage_pct": max_margin_usage_pct,
                },
                mode=mode,
            )

    details: dict[str, float] = {
        "equity": equity,
        "price": price,
        "stop_distance": stop_distance,
        "contract_size": contract_size,
        "volume_min": volume_min,
        "volume_max": volume_max,
        "volume_step": volume_step,
        "per_unit_loss": per_unit_loss,
        "target_risk": target_risk,
        "notional": notional,
        "margin_rate": margin_rate,
    }
    if capped:
        details["capped_to_max"] = 1.0
    if fixed_value is not None:
        details["requested_volume"] = fixed_value

    return SizeResult(
        accepted=True,
        volume=volume,
        risk_amount=risk_amount,
        margin_required=margin_required,
        notional=notional,
        reason=REASON_OK,
        code=None,
        details=details,
        capped=capped,
        mode=mode,
    )


__all__ = ["SizeResult", "size_trade"]