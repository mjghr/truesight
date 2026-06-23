"""Feature-matrix tests, including the leakage guard (ADR 0001)."""

from __future__ import annotations

import pandas as pd
import pytest

from truesight.features.dataset import (
    HERO_COL_PREFIX,
    build_dataset,
    build_hero_matrix,
)


def test_build_hero_matrix_signs_sides() -> None:
    # match 100: Radiant picks hero 1 & 2, Dire picks hero 3.
    picks = pd.DataFrame(
        {"match_id": [100, 100, 100], "hero_id": [1, 2, 3], "team": [0, 0, 1]}
    )
    X = build_hero_matrix(picks, match_ids=[100], hero_ids=[1, 2, 3, 4])

    assert list(X.columns) == [f"{HERO_COL_PREFIX}{h}" for h in (1, 2, 3, 4)]
    assert X.loc[100, "hero_1"] == 1  # radiant
    assert X.loc[100, "hero_2"] == 1
    assert X.loc[100, "hero_3"] == -1  # dire
    assert X.loc[100, "hero_4"] == 0  # not drafted


def test_build_hero_matrix_stable_columns_and_order() -> None:
    picks = pd.DataFrame({"match_id": [2], "hero_id": [5], "team": [0]})
    X = build_hero_matrix(picks, match_ids=[1, 2, 3], hero_ids=[5, 6])

    # Every match has every hero column; rows follow the requested order.
    assert list(X.index) == [1, 2, 3]
    assert list(X.columns) == ["hero_5", "hero_6"]
    assert list(X.loc[1]) == [0, 0]  # match with no picks → all zero


def test_empty_picks_yield_zero_matrix() -> None:
    X = build_hero_matrix(
        pd.DataFrame(columns=["match_id", "hero_id", "team"]),
        match_ids=[1],
        hero_ids=[1, 2],
    )
    assert X.shape == (1, 2)
    assert (X.values == 0).all()


@pytest.mark.db
def test_build_dataset_is_leakage_free(db_conn: object) -> None:
    """X must contain ONLY hero features — no outcome/post-game columns."""
    _seed(db_conn)
    ds = build_dataset(db_conn)  # type: ignore[arg-type]

    # Every feature column is a hero column; nothing post-game leaks in.
    assert all(c.startswith(HERO_COL_PREFIX) for c in ds.X.columns)
    forbidden = {"radiant_win", "duration", "start_time", "patch", "leagueid"}
    assert forbidden.isdisjoint(ds.X.columns)

    # X, y, meta are aligned on match_id.
    assert list(ds.X.index) == list(ds.y.index) == list(ds.meta.index)
    assert ds.y.name == "radiant_win"


@pytest.mark.db
def test_build_dataset_independent_of_outcome(db_conn: object) -> None:
    """Flipping the label must not change a single feature value."""
    _seed(db_conn)
    before = build_dataset(db_conn).X.copy()  # type: ignore[arg-type]

    db_conn.execute("UPDATE matches SET radiant_win = NOT radiant_win")  # type: ignore[attr-defined]
    db_conn.commit()  # type: ignore[attr-defined]

    after = build_dataset(db_conn).X  # type: ignore[arg-type]
    pd.testing.assert_frame_equal(before, after)


@pytest.mark.db
def test_build_dataset_orders_by_start_time(db_conn: object) -> None:
    _seed(db_conn)
    ds = build_dataset(db_conn)  # type: ignore[arg-type]
    # Seeded match 200 is earlier than 201 → must come first (temporal order).
    assert list(ds.X.index) == [200, 201]


def _seed(conn: object) -> None:
    """Insert two minimal matches with drafts and heroes."""
    cur = conn  # psycopg.Connection
    cur.execute(  # type: ignore[attr-defined]
        "INSERT INTO heroes (hero_id, name, localized_name) VALUES "
        "(1,'npc_a','A'),(2,'npc_b','B'),(3,'npc_c','C')"
    )
    cur.execute(  # type: ignore[attr-defined]
        "INSERT INTO matches "
        "(match_id, start_time, radiant_win, patch, leagueid, raw) "
        "VALUES (201, '2026-06-02 00:00+00', true, 60, 1, '{}'),"
        "       (200, '2026-06-01 00:00+00', false, 60, 1, '{}')"
    )
    cur.execute(  # type: ignore[attr-defined]
        "INSERT INTO draft_events (match_id, ord, is_pick, team, hero_id) VALUES "
        "(200,0,true,0,1),(200,1,true,1,2),(200,2,false,0,3),"
        "(201,0,true,0,2),(201,1,true,1,3)"
    )
    cur.commit()  # type: ignore[attr-defined]
