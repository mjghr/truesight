"""Database integration tests for the loader and pipeline.

Marked ``db``: they run in CI (Postgres service) and locally when
``docker compose up -d db`` is up; otherwise the ``db_conn`` fixture skips them.
"""

from __future__ import annotations

from typing import Any, cast

import httpx
import psycopg
import pytest

from truesight.ingestion.loader import upsert_heroes, upsert_match
from truesight.ingestion.models import Hero, parse_match
from truesight.ingestion.opendota import OpenDotaClient
from truesight.ingestion.pipeline import ingest_pro_matches

pytestmark = pytest.mark.db


def _count(conn: psycopg.Connection, table: str) -> int:
    row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    assert row is not None
    return int(row[0])


def test_upsert_match_writes_match_and_draft(
    db_conn: psycopg.Connection, match_detail: dict[str, Any]
) -> None:
    match = parse_match(match_detail)
    upsert_match(db_conn, match, raw=match_detail)

    assert _count(db_conn, "matches") == 1
    assert _count(db_conn, "draft_events") == 14


def test_upsert_match_is_idempotent(
    db_conn: psycopg.Connection, match_detail: dict[str, Any]
) -> None:
    match = parse_match(match_detail)
    upsert_match(db_conn, match, raw=match_detail)
    upsert_match(db_conn, match, raw=match_detail)  # re-run

    assert _count(db_conn, "matches") == 1
    assert _count(db_conn, "draft_events") == 14  # draft replaced, not duplicated


def test_upsert_heroes_idempotent(db_conn: psycopg.Connection) -> None:
    heroes = [Hero(1, "npc_dota_hero_antimage", "Anti-Mage")]
    upsert_heroes(db_conn, heroes)
    upsert_heroes(db_conn, [Hero(1, "npc_dota_hero_antimage", "Magina")])

    row = db_conn.execute(
        "SELECT localized_name FROM heroes WHERE hero_id = 1"
    ).fetchone()
    assert row is not None and row[0] == "Magina"  # updated in place
    assert _count(db_conn, "heroes") == 1


class _FakeClient:
    """In-memory stand-in for OpenDotaClient for pipeline tests."""

    def __init__(
        self, heroes: list[dict[str, Any]], matches: dict[int, dict[str, Any]]
    ) -> None:
        self._heroes = heroes
        self._matches = matches
        self.fetched: list[int] = []  # ids actually fetched via get_match

    def get_heroes(self) -> list[dict[str, Any]]:
        return self._heroes

    def get_patches(self) -> list[dict[str, Any]]:
        return [{"id": 60, "name": "7.41", "date": None}]

    def iter_pro_match_ids(self) -> Any:
        return iter(list(self._matches))

    def get_match(self, match_id: int) -> dict[str, Any]:
        self.fetched.append(match_id)
        return self._matches[match_id]


def test_pipeline_stores_full_drafts_and_skips_incomplete(
    db_conn: psycopg.Connection, match_detail: dict[str, Any]
) -> None:
    incomplete = {**match_detail, "match_id": 42, "picks_bans": []}
    fake = _FakeClient(
        heroes=[{"id": 1, "name": "npc_dota_hero_antimage", "localized_name": "AM"}],
        matches={match_detail["match_id"]: match_detail, 42: incomplete},
    )

    result = ingest_pro_matches(cast(OpenDotaClient, fake), db_conn, limit=10)

    assert result.stored == 1
    assert result.skipped == 1
    assert result.failed == 0
    assert result.skipped_existing == 0
    assert result.heroes == 1
    assert _count(db_conn, "matches") == 1


def test_pipeline_skips_already_stored_without_fetching(
    db_conn: psycopg.Connection, match_detail: dict[str, Any]
) -> None:
    fake = _FakeClient(
        heroes=[{"id": 1, "name": "npc_dota_hero_antimage", "localized_name": "AM"}],
        matches={match_detail["match_id"]: match_detail},
    )
    # First run stores the match.
    first = ingest_pro_matches(cast(OpenDotaClient, fake), db_conn, limit=10)
    assert first.stored == 1
    assert fake.fetched == [match_detail["match_id"]]

    # Second run: the id is already stored, so it must NOT be fetched again.
    fake.fetched.clear()
    second = ingest_pro_matches(cast(OpenDotaClient, fake), db_conn, limit=10)
    assert second.stored == 0
    assert second.skipped_existing == 1
    assert fake.fetched == []  # no wasted detail request
    assert _count(db_conn, "matches") == 1


def test_pipeline_tolerates_fetch_failures(
    db_conn: psycopg.Connection, match_detail: dict[str, Any]
) -> None:
    class FailingClient(_FakeClient):
        def get_match(self, match_id: int) -> dict[str, Any]:
            if match_id == 42:
                raise httpx.ConnectError("connection refused")
            return super().get_match(match_id)

    fake = FailingClient(
        heroes=[{"id": 1, "name": "npc_dota_hero_antimage", "localized_name": "AM"}],
        matches={match_detail["match_id"]: match_detail, 42: match_detail},
    )

    result = ingest_pro_matches(cast(OpenDotaClient, fake), db_conn, limit=10)

    # The failed fetch is counted and skipped; the good match still stores.
    assert result.stored == 1
    assert result.failed == 1
    assert _count(db_conn, "matches") == 1
