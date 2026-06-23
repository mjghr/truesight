"""Shared test fixtures.

DB tests run against a **separate** ``<dbname>_test`` database derived from
``DOTA__DATABASE_URL`` — never the real dataset DB — so running the test suite
can never truncate ingested data. The test database is created automatically on
first use (requires the role to have CREATEDB; CI's superuser and a local role
with ``ALTER ROLE ... CREATEDB`` both satisfy this).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from truesight.config import settings
from truesight.ingestion.schema import apply_schema

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> Any:
    """Load a JSON fixture from tests/fixtures/."""
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def match_detail() -> dict[str, Any]:
    return cast(dict[str, Any], load_fixture("match_detail.json"))


def _base_dbname() -> str:
    return str(conninfo_to_dict(settings.database_url).get("dbname", "dota"))


def _test_db_url() -> str:
    """Conninfo for the dedicated test database (real dbname + ``_test``)."""
    return make_conninfo(settings.database_url, dbname=f"{_base_dbname()}_test")


@pytest.fixture(scope="session")
def _ensure_test_db() -> None:
    """Create the ``<dbname>_test`` database if absent; skip if no DB reachable."""
    admin_url = make_conninfo(settings.database_url, dbname="postgres")
    test_db = f"{_base_dbname()}_test"
    try:
        admin = psycopg.connect(admin_url, connect_timeout=2, autocommit=True)
    except psycopg.OperationalError as exc:
        pytest.skip(f"no Postgres reachable at DOTA__DATABASE_URL: {exc}")
    with admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (test_db,)
        ).fetchone()
        if not exists:
            # Identifier can't be parameterized; it's derived from our own config.
            admin.execute(f'CREATE DATABASE "{test_db}"')


@pytest.fixture
def db_conn(_ensure_test_db: None) -> Iterator[psycopg.Connection]:
    """A clean connection to the test database.

    Applies the schema and truncates tables so each DB test starts empty. Never
    touches the real dataset database.
    """
    conn = psycopg.connect(_test_db_url(), connect_timeout=2)
    with conn:
        apply_schema(conn)
        conn.execute("TRUNCATE matches, draft_events, heroes, patches CASCADE")
        conn.commit()
        yield conn
