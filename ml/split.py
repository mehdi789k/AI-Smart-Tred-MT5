"""Chronological train/val/test split with purge/embargo gaps (P5-T1)."""

from __future__ import annotations


def time_series_split(
    n_rows: int,
    *,
    train_frac: float = 0.6,
    val_frac: float = 0.2,
    test_frac: float = 0.2,
    purge: int = 0,
    embargo: int = 0,
) -> dict[str, slice]:
    """Split ``n_rows`` chronologically into train/val/test index slices.

    ``gap = purge + embargo`` rows are dropped between train/val and val/test so
    label horizons do not leak across boundaries. Fractions must sum to 1 and the
    resulting test segment must be non-empty.
    """
    if n_rows < 3:
        raise ValueError("n_rows must be >= 3")
    fractions = (train_frac, val_frac, test_frac)
    if any(fraction < 0 for fraction in fractions):
        raise ValueError("fractions must be non-negative")
    if abs(sum(fractions) - 1.0) > 1e-9:
        raise ValueError("fractions must sum to 1")
    if purge < 0 or embargo < 0:
        raise ValueError("purge and embargo must be non-negative")

    gap = purge + embargo
    n_train = int(n_rows * train_frac)
    n_val = int(n_rows * val_frac)
    n_test = n_rows - n_train - n_val - 2 * gap
    if n_test <= 0:
        raise ValueError("split leaves no test rows; reduce purge/embargo or adjust fractions")

    train_stop = n_train
    val_start = train_stop + gap
    val_stop = val_start + n_val
    test_start = val_stop + gap

    return {
        "train": slice(0, train_stop),
        "val": slice(val_start, val_stop),
        "test": slice(test_start, n_rows),
    }