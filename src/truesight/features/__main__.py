"""Inspect the feature layer against the live database.

    uv run python -m truesight.features            # top contested heroes
    uv run python -m truesight.features --top 30   # show more

Prints the dataset shape and the most-contested heroes — a quick sanity check
that the draft features and meta stats look right.
"""

from __future__ import annotations

import argparse

import pandas as pd
import psycopg

from truesight.config import settings
from truesight.features.dataset import build_dataset
from truesight.features.meta_stats import hero_meta_stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect TrueSight draft features.")
    parser.add_argument("--top", type=int, default=20, help="rows of hero table")
    args = parser.parse_args()

    with psycopg.connect(settings.database_url) as conn:
        ds = build_dataset(conn)
        meta = hero_meta_stats(conn)

    print(f"dataset: X={ds.X.shape}  y={ds.y.shape}  radiant_winrate={ds.y.mean():.4f}")
    print(f"\nMost contested heroes (of {len(ds.X)} matches):\n")
    cols = ["hero", "picks", "bans", "contest_rate", "pick_winrate"]
    with pd.option_context("display.float_format", lambda v: f"{v:.3f}"):
        print(meta[cols].head(args.top).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
