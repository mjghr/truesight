"""Database schema (idempotent DDL).

Kept as plain ``CREATE TABLE IF NOT EXISTS`` for Phase 1 — simple and safe to
re-run. A migration tool can be introduced later if the schema starts evolving
(would warrant its own ADR).
"""

from __future__ import annotations

import psycopg

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS heroes (
    hero_id        INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    localized_name TEXT NOT NULL
);

-- Patch reference: maps OpenDota's integer patch index (matches.patch) to the
-- human version string, e.g. 60 -> "7.41". Populated from /constants/patch.
CREATE TABLE IF NOT EXISTS patches (
    patch_id    INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    released_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS matches (
    match_id        BIGINT PRIMARY KEY,
    start_time      TIMESTAMPTZ NOT NULL,
    radiant_win     BOOLEAN NOT NULL,
    duration        INTEGER,
    radiant_team_id INTEGER,
    dire_team_id    INTEGER,
    radiant_name    TEXT,
    dire_name       TEXT,
    leagueid        INTEGER,
    league_name     TEXT,
    series_id       BIGINT,
    series_type     INTEGER,
    patch           INTEGER,
    region          INTEGER,
    lobby_type      INTEGER,
    game_mode       INTEGER,
    raw             JSONB NOT NULL,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Draft is stored as one row per pick/ban, ordered within the match.
CREATE TABLE IF NOT EXISTS draft_events (
    match_id BIGINT   NOT NULL REFERENCES matches(match_id) ON DELETE CASCADE,
    ord      SMALLINT NOT NULL,
    is_pick  BOOLEAN  NOT NULL,
    team     SMALLINT NOT NULL,
    hero_id  INTEGER  NOT NULL,
    PRIMARY KEY (match_id, ord)
);

-- Temporal/patch-aware splits (Phase 3) query heavily on these.
CREATE INDEX IF NOT EXISTS idx_matches_start_time ON matches (start_time);
CREATE INDEX IF NOT EXISTS idx_matches_patch ON matches (patch);
CREATE INDEX IF NOT EXISTS idx_draft_events_hero ON draft_events (hero_id);
"""


def apply_schema(conn: psycopg.Connection) -> None:
    """Create all tables/indexes if absent. Idempotent."""
    conn.execute(SCHEMA_SQL)
    conn.commit()
