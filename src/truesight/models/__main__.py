"""Train + evaluate the win models against the live database.

    uv run python -m truesight.models                 # train + print metrics
    uv run python -m truesight.models --test-frac 0.25

Prints a metrics table comparing logreg and xgboost against the majority-class
baseline. Metrics are a reported artifact, not a pass/fail gate.
"""

from __future__ import annotations

import argparse

import psycopg

from truesight.config import settings
from truesight.features.dataset import build_dataset
from truesight.models.train import train_and_evaluate


def _patch_label(conn: psycopg.Connection) -> str:
    """Human description of the patch(es) in the data, e.g. '7.41'."""
    rows = conn.execute(
        "SELECT p.name FROM (SELECT DISTINCT patch FROM matches) m "
        "JOIN patches p ON p.patch_id = m.patch ORDER BY p.name"
    ).fetchall()
    names = [r[0] for r in rows]
    return ", ".join(names) if names else "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Train TrueSight win models.")
    parser.add_argument("--test-frac", type=float, default=0.2)
    args = parser.parse_args()

    with psycopg.connect(settings.database_url) as conn:
        ds = build_dataset(conn)
        patches = _patch_label(conn)

    report = train_and_evaluate(ds, test_frac=args.test_frac)

    print(
        f"patch(es): {patches}  |  seed={report.seed}  |  "
        f"train={report.n_train} test={report.n_test}  |  "
        f"split_time={report.split_time}"
    )
    print(f"baseline (majority class) accuracy: {report.baseline_accuracy:.4f}\n")

    header = (
        f"{'model':<10}{'accuracy':>10}{'roc_auc':>10}{'log_loss':>10}{'brier':>10}"
    )
    print(header)
    print("-" * len(header))
    for r in report.results:
        m = r.metrics
        print(
            f"{r.name:<10}{m.accuracy:>10.4f}{m.roc_auc:>10.4f}"
            f"{m.log_loss:>10.4f}{m.brier:>10.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
