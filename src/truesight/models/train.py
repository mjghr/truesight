"""Train and evaluate the win-probability models on a temporal split.

Two models over the same draft features:
- **logreg** — interpretable baseline; each hero gets a weight (≈ its strength
  on a side). This is the floor a fancier model must beat.
- **xgboost** — gradient-boosted trees; picks up hero interactions
  (synergy/counter) the linear model can't.

Everything is seeded from ``settings.random_seed`` for reproducible metrics.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier

from truesight.config import settings
from truesight.features.dataset import Dataset
from truesight.models.evaluate import Metrics, evaluate, majority_baseline_accuracy
from truesight.models.split import temporal_split


@dataclass(frozen=True, slots=True)
class ModelResult:
    name: str
    metrics: Metrics


@dataclass(frozen=True, slots=True)
class TrainReport:
    """Outcome of a training run — the reported artifact."""

    results: list[ModelResult]
    baseline_accuracy: float
    n_train: int
    n_test: int
    split_time: pd.Timestamp | None
    seed: int


def build_logreg(seed: int) -> LogisticRegression:
    # L2-regularized; features are bounded {-1,0,+1} so no scaling needed.
    return LogisticRegression(max_iter=2000, C=1.0, random_state=seed)


def build_xgboost(seed: int) -> XGBClassifier:
    return XGBClassifier(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        eval_metric="logloss",
        random_state=seed,
        n_jobs=4,
    )


def train_and_evaluate(
    ds: Dataset, *, test_frac: float = 0.2, seed: int | None = None
) -> TrainReport:
    """Fit both models on the temporal split and return held-out metrics."""
    seed = settings.random_seed if seed is None else seed
    split = temporal_split(ds, test_frac=test_frac)

    results: list[ModelResult] = []
    for name, model in (
        ("logreg", build_logreg(seed)),
        ("xgboost", build_xgboost(seed)),
    ):
        model.fit(split.X_train, split.y_train)
        proba = model.predict_proba(split.X_test)[:, 1]
        results.append(ModelResult(name=name, metrics=evaluate(split.y_test, proba)))

    return TrainReport(
        results=results,
        baseline_accuracy=majority_baseline_accuracy(split.y_train, split.y_test),
        n_train=len(split.X_train),
        n_test=len(split.X_test),
        split_time=split.split_time,
        seed=seed,
    )
