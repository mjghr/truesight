"""Evaluation metrics for win-probability predictions.

Reports ranking (ROC AUC), probability quality (log loss, Brier), and accuracy.
For a draft-only pro model these are expected to be modest — the honest bar is
beating the majority-class baseline, not hitting a flashy number.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)


@dataclass(frozen=True, slots=True)
class Metrics:
    """Held-out metrics for one model."""

    accuracy: float
    roc_auc: float
    log_loss: float
    brier: float
    n: int


def evaluate(
    y_true: ArrayLike, p_pred: ArrayLike, *, threshold: float = 0.5
) -> Metrics:
    """Compute metrics from true labels and predicted P(Radiant win)."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(p_pred, dtype=float)
    preds = (p >= threshold).astype(int)
    return Metrics(
        accuracy=float(accuracy_score(y, preds)),
        roc_auc=float(roc_auc_score(y, p)),
        log_loss=float(log_loss(y, p, labels=[0, 1])),
        brier=float(brier_score_loss(y, p)),
        n=int(y.size),
    )


def majority_baseline_accuracy(y_train: ArrayLike, y_test: ArrayLike) -> float:
    """Accuracy of always predicting the training-set majority class.

    This is the honest bar the models must clear (≈ the Radiant win rate).
    """
    train = np.asarray(y_train, dtype=int)
    test = np.asarray(y_test, dtype=int)
    majority = int(round(float(train.mean())))
    return float((test == majority).mean())
