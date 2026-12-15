from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.features import add_features, future_shuffle
from ml.label import make_labels
from ml.split import time_series_split


def _bars(n_rows: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    close = 100 + np.cumsum(rng.normal(0, 1, n_rows))
    high = close + rng.uniform(0.1, 1.0, n_rows)
    low = close - rng.uniform(0.1, 1.0, n_rows)
    return pd.DataFrame(
        {
            "open": close - rng.uniform(0, 0.5, n_rows),
            "high": high,
            "low": low,
            "close": close,
            "volume": rng.integers(100, 1000, n_rows),
            "spread": rng.uniform(0.0001, 0.001, n_rows),
        }
    )


def test_future_shuffle_does_not_change_past_features() -> None:
    frame = _bars(200)
    features = add_features(frame)
    cutoff = 120

    shuffled = future_shuffle(frame, cutoff, seed=3)
    shuffled_features = add_features(shuffled)

    pd.testing.assert_frame_equal(
        features.loc[:cutoff],
        shuffled_features.loc[:cutoff],
        check_dtype=False,
    )


def test_modifying_a_future_bar_does_not_change_past_features() -> None:
    frame = _bars(200)
    features = add_features(frame)

    tampered = frame.copy()
    tampered.loc[150:, "close"] = tampered.loc[150:, "close"] * 10
    tampered_features = add_features(tampered)

    cutoff = 149
    pd.testing.assert_frame_equal(
        features.loc[:cutoff],
        tampered_features.loc[:cutoff],
        check_dtype=False,
    )


def test_labels_use_only_future_bars() -> None:
    close = pd.Series(np.linspace(100, 200, 100))
    labels = make_labels(close, horizon=3, threshold=0.01)

    # Last three rows have no forward window.
    assert labels.iloc[-3:].isna().all()

    # Changing a past bar must not change labels computed later.
    past = close.copy()
    past.iloc[:50] = past.iloc[:50] * 100
    past_labels = make_labels(past, horizon=3, threshold=0.01)
    pd.testing.assert_series_equal(labels.iloc[60:], past_labels.iloc[60:])


def test_labels_observe_the_forward_window() -> None:
    close = pd.Series([10.0, 11.0, 12.0, 13.0])
    labels = make_labels(close, horizon=1, threshold=0.0)
    assert labels.iloc[0] == 1
    assert labels.iloc[1] == 1
    assert labels.iloc[2] == 1
    assert pd.isna(labels.iloc[3])


def test_split_respects_purge_and_embargo() -> None:
    splits = time_series_split(100, train_frac=0.6, val_frac=0.2, test_frac=0.2, purge=2, embargo=1)

    gap = 2 + 1
    assert splits["train"].stop + gap == splits["val"].start
    assert splits["val"].stop + gap == splits["test"].start
    assert splits["train"].stop <= splits["val"].start
    assert splits["val"].stop <= splits["test"].start
    assert splits["test"].stop == 100


def test_split_without_gaps_is_contiguous() -> None:
    splits = time_series_split(100)
    assert splits["train"].stop == splits["val"].start
    assert splits["val"].stop == splits["test"].start
    assert splits["test"].stop == 100


@pytest.mark.parametrize(
    "kwargs",
    [
        {"train_frac": 0.5, "val_frac": 0.5, "test_frac": 0.5},
        {"train_frac": -0.1, "val_frac": 0.5, "test_frac": 0.6},
        {"train_frac": 0.6, "val_frac": 0.2, "test_frac": 0.2, "purge": 60},
    ],
)
def test_split_rejects_invalid_configuration(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        time_series_split(100, **kwargs)