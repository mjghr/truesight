"""Temporal-split tests — the anti-leakage guarantee for evaluation."""

from __future__ import annotations

import pandas as pd
import pytest

from truesight.features.dataset import Dataset
from truesight.models.split import temporal_split


def _make_ds(n: int) -> Dataset:
    index = pd.Index(range(n), name="match_id")
    X = pd.DataFrame({"hero_1": [1] * n}, index=index, dtype="int8")
    y = pd.Series([0, 1] * (n // 2), index=index, name="radiant_win")
    meta = pd.DataFrame(
        {
            "start_time": pd.date_range("2026-06-01", periods=n, freq="h"),
            "patch": [60] * n,
            "leagueid": [1] * n,
        },
        index=index,
    )
    return Dataset(X=X, y=y, meta=meta)


def test_split_sizes() -> None:
    s = temporal_split(_make_ds(100), test_frac=0.2)
    assert (len(s.X_train), len(s.X_test)) == (80, 20)
    assert (len(s.y_train), len(s.y_test)) == (80, 20)


def test_split_is_chronological_no_future_leak() -> None:
    ds = _make_ds(100)
    s = temporal_split(ds, test_frac=0.2)
    # The newest train match precedes the oldest test match.
    assert list(s.X_train.index)[-1] < list(s.X_test.index)[0]
    assert s.split_time == ds.meta["start_time"].iloc[80]


def test_split_validates_fraction() -> None:
    ds = _make_ds(10)
    with pytest.raises(ValueError):
        temporal_split(ds, test_frac=0.0)
    with pytest.raises(ValueError):
        temporal_split(ds, test_frac=1.0)
