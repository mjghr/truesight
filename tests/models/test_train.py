"""Training-pipeline tests on a small synthetic dataset with real signal."""

from __future__ import annotations

import numpy as np
import pandas as pd

from truesight.features.dataset import Dataset
from truesight.models.train import train_and_evaluate


def _make_signal_ds(n: int = 160, seed: int = 0) -> Dataset:
    """Two hero features where hero_1 on Radiant genuinely raises win prob."""
    rng = np.random.default_rng(seed)
    hero1 = rng.integers(-1, 2, size=n)
    hero2 = rng.integers(-1, 2, size=n)
    logit = 1.5 * hero1 - 0.5 * hero2
    prob = 1.0 / (1.0 + np.exp(-logit))
    y = (rng.random(n) < prob).astype(int)

    index = pd.Index(range(n), name="match_id")
    X = pd.DataFrame(
        {"hero_1": hero1.astype("int8"), "hero_2": hero2.astype("int8")}, index=index
    )
    meta = pd.DataFrame(
        {
            "start_time": pd.date_range("2026-06-01", periods=n, freq="h"),
            "patch": [60] * n,
            "leagueid": [1] * n,
        },
        index=index,
    )
    return Dataset(X=X, y=pd.Series(y, index=index, name="radiant_win"), meta=meta)


def test_report_structure_and_ranges() -> None:
    report = train_and_evaluate(_make_signal_ds(), test_frac=0.25, seed=42)

    assert {r.name for r in report.results} == {"logreg", "xgboost"}
    assert report.n_train + report.n_test == 160
    assert 0.0 <= report.baseline_accuracy <= 1.0
    for r in report.results:
        assert 0.0 <= r.metrics.accuracy <= 1.0
        assert 0.0 <= r.metrics.roc_auc <= 1.0
        assert r.metrics.n == report.n_test


def test_logreg_is_deterministic() -> None:
    ds = _make_signal_ds()
    a = train_and_evaluate(ds, seed=42).results[0].metrics
    b = train_and_evaluate(ds, seed=42).results[0].metrics
    assert a == b


def test_learns_signal_better_than_baseline() -> None:
    # With a real signal, logreg AUC should beat a coin flip.
    report = train_and_evaluate(_make_signal_ds(n=400), test_frac=0.25, seed=42)
    logreg = next(r for r in report.results if r.name == "logreg")
    assert logreg.metrics.roc_auc > 0.6
