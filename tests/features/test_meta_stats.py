"""Hero meta-stats tests."""

from __future__ import annotations

import pytest

from truesight.features.meta_stats import hero_meta_stats


@pytest.mark.db
def test_meta_stats_counts_and_winrate(db_conn: object) -> None:
    _seed(db_conn)
    stats = hero_meta_stats(db_conn)  # type: ignore[arg-type]

    # Hero 1: picked in both matches by Radiant. Match 200 radiant lost,
    # match 201 radiant won → 1 win of 2 picks → 0.5 pick win-rate.
    assert stats.loc[1, "picks"] == 2
    assert stats.loc[1, "bans"] == 0
    assert stats.loc[1, "pick_winrate"] == pytest.approx(0.5)
    assert stats.loc[1, "contest_rate"] == pytest.approx(1.0)  # 2/2 matches

    # Hero 3: banned once, never picked → pick_winrate is NaN.
    assert stats.loc[3, "bans"] == 1
    assert stats.loc[3, "picks"] == 0
    winrate3 = stats.loc[3, "pick_winrate"]
    assert winrate3 != winrate3  # NaN


@pytest.mark.db
def test_meta_stats_sorted_by_contest_rate(db_conn: object) -> None:
    _seed(db_conn)
    stats = hero_meta_stats(db_conn)  # type: ignore[arg-type]
    assert stats["contest_rate"].is_monotonic_decreasing


def _seed(conn: object) -> None:
    conn.execute(  # type: ignore[attr-defined]
        "INSERT INTO heroes (hero_id, name, localized_name) VALUES "
        "(1,'npc_a','A'),(2,'npc_b','B'),(3,'npc_c','C')"
    )
    conn.execute(  # type: ignore[attr-defined]
        "INSERT INTO matches "
        "(match_id, start_time, radiant_win, patch, leagueid, raw) "
        "VALUES (200,'2026-06-01 00:00+00', false, 60, 1, '{}'),"
        "       (201,'2026-06-02 00:00+00', true, 60, 1, '{}')"
    )
    # H1 picked radiant both; H2 picked dire both; H3 banned once.
    conn.execute(  # type: ignore[attr-defined]
        "INSERT INTO draft_events (match_id, ord, is_pick, team, hero_id) VALUES "
        "(200,0,true,0,1),(200,1,true,1,2),(200,2,false,0,3),"
        "(201,0,true,0,1),(201,1,true,1,2)"
    )
    conn.commit()  # type: ignore[attr-defined]
