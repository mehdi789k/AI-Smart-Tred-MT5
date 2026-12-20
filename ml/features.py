"""Leakage-safe feature, label, and split utilities (P5-T1).

All features are causal: row t only uses data at or before t. Labels use only
future bars. Splits reserve purge/embargo gaps so training labels never overlap
the next segment.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

_REQUIRED_COLUMNS = ("open", "high", "low", "close")


def _check_columns(frame: pd.DataFrame) -> None:
    missing = [column for column in _REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")


def add_features(
    frame: pd.DataFrame,
    *,
    fast: int = 10,
    slow: int = 20,
    atr_period: int = 14,
    volatility_window: int = 20,
    volume_window: int = 20,
) -> pd.DataFrame:
    """Return a copy with causal feature columns added.

    Parameters
    ----------
    frame:
        Bars with open/high/low/close (and optionally volume/spread).
    fast, slow:
        Short/long simple moving-average windows.
    atr_period:
        Average true-range window.
    volatility_window:
        Rolling standard-deviation window for returns.
    volume_window:
        Rolling mean/std window for the volume z-score.

    Notes
    -----
    Every window is trailing, so a row never reads a later bar. Early rows may
    have NaN when a window has not filled yet, which is intentional.
    """
    _check_columns(frame)
    out = frame.copy()
    close = out["close"].astype(float)
    out["return_1"] = close.pct_change()

    out[f"volatility_{volatility_window}"] = out["return_1"].rolling(
        volatility_window, min_periods=1
    ).std()

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            out["high"] - out["low"],
            (out["high"] - previous_close).abs(),
            (out["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out[f"atr_{atr_period}"] = true_range.rolling(atr_period, min_periods=1).mean()

    for name, window in (("fast", fast), ("slow", slow)):
        sma = close.rolling(window, min_periods=1).mean()
        out[f"dist_sma_{name}"] = close / sma - 1.0

    if "volume" in out.columns:
        volume = out["volume"].astype(float)
        mean = volume.rolling(volume_window, min_periods=1).mean()
        std = volume.rolling(volume_window, min_periods=1).std()
        out["volume_z"] = (volume - mean) / std.replace(0.0, np.nan)

    if "spread" in out.columns:
        out["spread_bps"] = out["spread"].astype(float) * 10_000.0

    return out


def future_shuffle(frame: pd.DataFrame, cutoff: int, *, seed: int = 0) -> pd.DataFrame:
    """Permute rows strictly after ``cutoff`` in place.

    Used to prove causality: features for rows at or before ``cutoff`` must not
    change when later bars are reordered.
    """
    out = frame.copy()
    positions = np.arange(cutoff + 1, len(out))
    if positions.size < 2:
        return out
    rng = np.random.default_rng(seed)
    permuted = rng.permutation(positions)
    out.iloc[positions, :] = out.iloc[permuted, :].to_numpy()
    return out


def causal_feature_check(
    frame: pd.DataFrame,
    cutoff: int,
    *,
    feature_builder=add_features,
    seed: int = 0,
) -> bool:
    """Return True when features at/before ``cutoff`` ignore later rows.

    The check rebuilds features on the original frame and on a frame whose rows
    after ``cutoff`` are permuted, then compares the prefix. A leaky feature
    builder that reads future data fails the comparison.
    """
    if len(frame) < 2:
        return True
    cutoff = max(0, min(cutoff, len(frame) - 2))
    features = feature_builder(frame)
    shuffled = future_shuffle(frame, cutoff, seed=seed)
    shuffled_features = feature_builder(shuffled)
    left = features.loc[:cutoff].reset_index(drop=True)
    right = shuffled_features.loc[:cutoff].reset_index(drop=True)
    try:
        pd.testing.assert_frame_equal(left, right, check_dtype=False)
    except AssertionError:
        return False
    return True