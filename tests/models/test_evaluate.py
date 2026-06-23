"""Metric tests on toy inputs with known answers."""

from __future__ import annotations

from truesight.models.evaluate import evaluate, majority_baseline_accuracy


def test_perfect_predictions() -> None:
    m = evaluate([0, 1, 0, 1], [0.1, 0.9, 0.2, 0.8])
    assert m.accuracy == 1.0
    assert m.roc_auc == 1.0
    assert m.n == 4
    assert m.log_loss < 0.5  # confident & correct → low loss


def test_worst_ranking_has_low_auc() -> None:
    # Predictions perfectly anti-correlated with truth → AUC 0.
    m = evaluate([0, 1, 0, 1], [0.9, 0.1, 0.8, 0.2])
    assert m.roc_auc == 0.0


def test_majority_baseline_predicts_train_majority() -> None:
    # Train majority is 1 → predict 1; test has two 1s of four → 0.5.
    assert majority_baseline_accuracy([1, 1, 1, 0], [1, 1, 0, 0]) == 0.5
