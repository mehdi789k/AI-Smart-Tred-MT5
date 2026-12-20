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

    # Additional causal indicators: oscillator, trend/volatility, and position
    # within recent ranges. All calculations use trailing windows only.
    rsi_period = 14
    delta = close.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1.0 / rsi_period, adjust=False).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / rsi_period, adjust=False).mean()
    rs = gain / loss.replace(0.0, np.nan)
    out["rsi_14"] = 100.0 - (100.0 / (1.0 + rs))

    macd_fast, macd_slow, macd_signal = 12, 26, 9
    macd_line = close.ewm(span=macd_fast, adjust=False).mean() - close.ewm(
        span=macd_slow, adjust=False
    ).mean()
    out["macd"] = macd_line
    out["macd_signal"] = macd_line.ewm(span=macd_signal, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    bb_period, bb_std = 20, 2.0
    bb_mid = close.rolling(bb_period, min_periods=1).mean()
    bb_sd = close.rolling(bb_period, min_periods=1).std()
    out["bb_upper"] = bb_mid + bb_std * bb_sd
    out["bb_lower"] = bb_mid - bb_std * bb_sd
    out["bb_width"] = (out["bb_upper"] - out["bb_lower"]) / bb_mid
    out["bb_pctb"] = (close - out["bb_lower"]) / (out["bb_upper"] - out["bb_lower"])

    donchian_period = 20
    high_high = out["high"].rolling(donchian_period, min_periods=1).max()
    low_low = out["low"].rolling(donchian_period, min_periods=1).min()
    range_ = (high_high - low_low).replace(0.0, np.nan)
    out["donchian_pos"] = (close - low_low) / range_
    out["donchian_dist_high"] = (close - high_high) / out["atr_14"].replace(0.0, np.nan)
    out["donchian_dist_low"] = (close - low_low) / out["atr_14"].replace(0.0, np.nan)

    # ADX (Wilder smoothing) on highs/lows/close.
    up_move = out["high"].diff()
    down_move = -out["low"].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    plus_dm = pd.Series(plus_dm, index=out.index).ewm(
        alpha=1.0 / 14, adjust=False
    ).mean()
    minus_dm = pd.Series(minus_dm, index=out.index).ewm(
        alpha=1.0 / 14, adjust=False
    ).mean()
    atr = out["atr_14"].replace(0.0, np.nan)
    plus_di = 100.0 * plus_dm / atr
    minus_di = 100.0 * minus_dm / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)
    out["adx_14"] = dx.ewm(alpha=1.0 / 14, adjust=False).mean()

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