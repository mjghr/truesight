"""Shared test fixtures."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import psycopg
import pytest

from truesight.config import settings
from truesight.ingestion.schema import apply_schema

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> Any:
    """Load a JSON fixture from tests/fixtures/."""
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def match_detail() -> dict[str, Any]:
    return cast(dict[str, Any], load_fixture("match_detail.json"))


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection]:
    """A clean Postgres connection, or skip if none is reachable.

    Applies the schema and truncates tables so each DB test starts empty.
    Marked tests run in CI (Postgres service) and locally when
    ``docker compose up -d db`` is running.
    """
    try:
        conn = psycopg.connect(settings.database_url, connect_timeout=2)
    except psycopg.OperationalError as exc:
        pytest.skip(f"no Postgres reachable at DOTA__DATABASE_URL: {exc}")

    with conn:
        apply_schema(conn)
        conn.execute("TRUNCATE matches, draft_events, heroes CASCADE")
        conn.commit()
        yield conn
