"""Build the modeling dataset from stored drafts.

LEAKAGE RULE (ADR 0001): features (``X``) may use ONLY information knowable at
draft time — which heroes were picked and by which side. The match outcome is
used solely as the label (``y``), never as an input feature. Post-game data
(gold, duration, tower state) must never appear in ``X``.

Encoding: each match becomes a signed hero one-hot row — ``+1`` if Radiant
picked the hero, ``-1`` if Dire picked it, ``0`` otherwise. A logistic
regression on this learns a per-hero contribution to Radiant's win probability;
tree models pick up hero interactions (synergy/counter) on top.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd
import psycopg

HERO_COL_PREFIX = "hero_"

# Columns describing each match that are NOT features (metadata / label only).
_META_COLS = ["start_time", "patch", "leagueid"]


@dataclass(frozen=True, slots=True)
class Dataset:
    """A leakage-safe modeling dataset, all aligned on ``match_id`` and ordered
    by match start time (so a temporal split is a simple row slice).

    ``X``    — one signed hero one-hot row per match (features only).
    ``y``    — ``radiant_win`` as 0/1, the label.
    ``meta`` — start_time / patch / leagueid; for splitting & analysis, never a
               model input.
    """

    X: pd.DataFrame
    y: pd.Series
    meta: pd.DataFrame


def load_hero_ids(conn: psycopg.Connection) -> list[int]:
    """All known hero ids, sorted — defines a stable feature-column set so every
    match shares the same columns even if a hero wasn't drafted in it."""
    rows = conn.execute("SELECT hero_id FROM heroes ORDER BY hero_id").fetchall()
    return [int(r[0]) for r in rows]


def load_matches(conn: psycopg.Connection) -> pd.DataFrame:
    """Match rows ordered by (start_time, match_id) — chronological order."""
    rows = conn.execute(
        "SELECT match_id, radiant_win, start_time, patch, leagueid "
        "FROM matches ORDER BY start_time, match_id"
    ).fetchall()
    return pd.DataFrame(rows, columns=["match_id", "radiant_win", *_META_COLS])


def load_picks(conn: psycopg.Connection) -> pd.DataFrame:
    """Pick events only (bans excluded) — picks are the draft features."""
    rows = conn.execute(
        "SELECT match_id, hero_id, team FROM draft_events WHERE is_pick = true"
    ).fetchall()
    return pd.DataFrame(rows, columns=["match_id", "hero_id", "team"])


def build_hero_matrix(
    picks: pd.DataFrame,
    match_ids: Sequence[int],
    hero_ids: Sequence[int],
) -> pd.DataFrame:
    """Signed hero one-hot matrix: +1 Radiant (team 0), -1 Dire (team 1).

    Rows are ``match_ids`` (in the given order), columns are every hero id.
    Depends only on the draft — never on the outcome.
    """
    columns = [f"{HERO_COL_PREFIX}{h}" for h in hero_ids]
    index = pd.Index(match_ids, name="match_id")

    if picks.empty:
        return pd.DataFrame(0, index=index, columns=columns, dtype="int8")

    signed = picks.assign(
        col=HERO_COL_PREFIX + picks["hero_id"].astype(str),
        val=picks["team"].map({0: 1, 1: -1}).astype("int8"),
    )
    wide = signed.pivot_table(
        index="match_id", columns="col", values="val", aggfunc="sum", fill_value=0
    )
    return wide.reindex(index=index, columns=columns, fill_value=0).astype("int8")


def build_dataset(conn: psycopg.Connection) -> Dataset:
    """Assemble the leakage-safe ``(X, y, meta)`` dataset from the database."""
    matches = load_matches(conn)
    hero_ids = load_hero_ids(conn)
    picks = load_picks(conn)

    match_ids = [int(m) for m in matches["match_id"]]
    X = build_hero_matrix(picks, match_ids, hero_ids)

    indexed = matches.set_index("match_id")
    y = indexed["radiant_win"].astype("int8").reindex(X.index)
    y.name = "radiant_win"
    meta = indexed[_META_COLS].reindex(X.index)
    return Dataset(X=X, y=y, meta=meta)
