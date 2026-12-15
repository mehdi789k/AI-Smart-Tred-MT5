"""Labels that read only future bars (P5-T1)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def make_labels(
    close: pd.Series,
    *,
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
) -> pd.Series:
    """Return +1/0/-1 from the forward return over ``horizon`` bars.

    The label at time ``t`` uses ``close[t + horizon]`` and ``close[t]`` only.
    Rows without a full forward window are NaN. ``cost_bps`` is subtracted from
    the gross return so thresholds reflect net-of-cost edge.
    """
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    if threshold < 0:
        raise ValueError("threshold must be >= 0")

    prices = close.astype(float)
    future = prices.shift(-horizon)
    gross_return = future / prices - 1.0
    net_return = gross_return - cost_bps / 10_000.0

    labels = pd.Series(0, index=prices.index, dtype="int64")
    labels[net_return > threshold] = 1
    labels[net_return < -threshold] = -1
    labels[net_return.isna()] = np.nan
    return labels.astype("float64")