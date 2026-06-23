"""Temporal train/test split.

NEVER random-split matches: the meta drifts over time, so a later match must
never be used to train a model evaluated on an earlier one (ADR 0001). The
``Dataset`` is already ordered by match start time, so a chronological split is
a simple row slice — the last ``test_frac`` of matches becomes the test set.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from truesight.features.dataset import Dataset


@dataclass(frozen=True, slots=True)
class Split:
    """A chronological train/test split (test set is the most recent matches)."""

    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series
    split_time: pd.Timestamp | None  # start_time of the first test match


def temporal_split(ds: Dataset, test_frac: float = 0.2) -> Split:
    """Split chronologically: earliest matches train, latest ``test_frac`` test."""
    if not 0.0 < test_frac < 1.0:
        raise ValueError("test_frac must be in (0, 1)")

    n = len(ds.X)
    n_test = max(1, round(n * test_frac))
    n_train = n - n_test
    if n_train <= 0:
        raise ValueError(f"not enough data to split: n={n}, test_frac={test_frac}")

    split_time: pd.Timestamp | None = None
    if "start_time" in ds.meta.columns:
        split_time = ds.meta["start_time"].iloc[n_train]

    return Split(
        X_train=ds.X.iloc[:n_train],
        X_test=ds.X.iloc[n_train:],
        y_train=ds.y.iloc[:n_train],
        y_test=ds.y.iloc[n_train:],
        split_time=split_time,
    )
