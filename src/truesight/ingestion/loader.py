"""Idempotent upserts of parsed matches and heroes into Postgres.

Re-running ingestion over the same matches must converge to the same state, so
match rows are upserted and a match's draft is replaced wholesale inside one
transaction.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from truesight.ingestion.models import Hero, Match, Patch

_UPSERT_MATCH = """
INSERT INTO matches (
    match_id, start_time, radiant_win, duration,
    radiant_team_id, dire_team_id, radiant_name, dire_name,
    leagueid, league_name, series_id, series_type,
    patch, region, lobby_type, game_mode, raw
) VALUES (
    %(match_id)s, %(start_time)s, %(radiant_win)s, %(duration)s,
    %(radiant_team_id)s, %(dire_team_id)s, %(radiant_name)s, %(dire_name)s,
    %(leagueid)s, %(league_name)s, %(series_id)s, %(series_type)s,
    %(patch)s, %(region)s, %(lobby_type)s, %(game_mode)s, %(raw)s
)
ON CONFLICT (match_id) DO UPDATE SET
    start_time      = EXCLUDED.start_time,
    radiant_win     = EXCLUDED.radiant_win,
    duration        = EXCLUDED.duration,
    radiant_team_id = EXCLUDED.radiant_team_id,
    dire_team_id    = EXCLUDED.dire_team_id,
    radiant_name    = EXCLUDED.radiant_name,
    dire_name       = EXCLUDED.dire_name,
    leagueid        = EXCLUDED.leagueid,
    league_name     = EXCLUDED.league_name,
    series_id       = EXCLUDED.series_id,
    series_type     = EXCLUDED.series_type,
    patch           = EXCLUDED.patch,
    region          = EXCLUDED.region,
    lobby_type      = EXCLUDED.lobby_type,
    game_mode       = EXCLUDED.game_mode,
    raw             = EXCLUDED.raw,
    ingested_at     = now()
"""

_INSERT_DRAFT = """
INSERT INTO draft_events (match_id, ord, is_pick, team, hero_id)
VALUES (%s, %s, %s, %s, %s)
"""

_UPSERT_HERO = """
INSERT INTO heroes (hero_id, name, localized_name)
VALUES (%(hero_id)s, %(name)s, %(localized_name)s)
ON CONFLICT (hero_id) DO UPDATE SET
    name = EXCLUDED.name,
    localized_name = EXCLUDED.localized_name
"""


def upsert_match(conn: psycopg.Connection, match: Match, raw: dict[str, Any]) -> None:
    """Insert/update a match and replace its draft, atomically.

    ``raw`` is the original API payload, stored as JSONB so matches can be
    re-parsed later without re-fetching from OpenDota.
    """
    with conn.transaction():
        conn.execute(
            _UPSERT_MATCH,
            {
                "match_id": match.match_id,
                "start_time": match.start_time,
                "radiant_win": match.radiant_win,
                "duration": match.duration,
                "radiant_team_id": match.radiant_team_id,
                "dire_team_id": match.dire_team_id,
                "radiant_name": match.radiant_name,
                "dire_name": match.dire_name,
                "leagueid": match.leagueid,
                "league_name": match.league_name,
                "series_id": match.series_id,
                "series_type": match.series_type,
                "patch": match.patch,
                "region": match.region,
                "lobby_type": match.lobby_type,
                "game_mode": match.game_mode,
                "raw": Jsonb(raw),
            },
        )
        conn.execute("DELETE FROM draft_events WHERE match_id = %s", (match.match_id,))
        with conn.cursor() as cur:
            cur.executemany(
                _INSERT_DRAFT,
                [
                    (match.match_id, e.order, e.is_pick, e.team, e.hero_id)
                    for e in match.draft
                ],
            )


_UPSERT_PATCH = """
INSERT INTO patches (patch_id, name, released_at)
VALUES (%(patch_id)s, %(name)s, %(released_at)s)
ON CONFLICT (patch_id) DO UPDATE SET
    name = EXCLUDED.name,
    released_at = EXCLUDED.released_at
"""


def upsert_patches(conn: psycopg.Connection, patches: Iterable[Patch]) -> int:
    """Upsert patch reference rows. Returns the count written."""
    rows = [
        {"patch_id": p.patch_id, "name": p.name, "released_at": p.released_at}
        for p in patches
    ]
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(_UPSERT_PATCH, rows)
    return len(rows)


def upsert_heroes(conn: psycopg.Connection, heroes: Iterable[Hero]) -> int:
    """Upsert hero reference rows. Returns the count written."""
    rows = [
        {"hero_id": h.hero_id, "name": h.name, "localized_name": h.localized_name}
        for h in heroes
    ]
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(_UPSERT_HERO, rows)
    return len(rows)
