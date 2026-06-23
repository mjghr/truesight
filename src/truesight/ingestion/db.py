"""Database connection helper (psycopg 3)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg

from truesight.config import settings


@contextmanager
def connect(database_url: str | None = None) -> Iterator[psycopg.Connection]:
    """Open a Postgres connection as a context manager.

    Defaults to ``settings.database_url``. The connection is committed on clean
    exit and rolled back on exception, then always closed.
    """
    url = database_url or settings.database_url
    with psycopg.connect(url) as conn:
        yield conn
