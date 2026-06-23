"""Patch reference data: parsing, client fetch, and idempotent upsert."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from truesight.ingestion.loader import upsert_patches
from truesight.ingestion.models import Patch, parse_patch
from truesight.ingestion.opendota import OpenDotaClient, RateLimiter


def test_parse_patch_with_z_timestamp() -> None:
    p = parse_patch({"id": 60, "name": "7.41", "date": "2026-03-24T00:50:59.580Z"})
    assert p.patch_id == 60
    assert p.name == "7.41"
    assert p.released_at is not None
    assert p.released_at.year == 2026


def test_parse_patch_without_date() -> None:
    p = parse_patch({"id": 1, "name": "7.00", "date": None})
    assert p.released_at is None


def test_get_patches_hits_constants_endpoint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/constants/patch")
        return httpx.Response(200, json=[{"id": 60, "name": "7.41", "date": None}])

    transport = httpx.MockTransport(handler)
    http = httpx.Client(transport=transport, base_url="https://api.opendota.com/api")
    limiter = RateLimiter(60, now=lambda: 0.0, sleep=lambda _s: None)
    with OpenDotaClient(client=http, rate_limiter=limiter, sleep=lambda _s: None) as c:
        patches = c.get_patches()
    assert patches == [{"id": 60, "name": "7.41", "date": None}]


@pytest.mark.db
def test_upsert_patches_is_idempotent(db_conn: object) -> None:
    patches = [
        Patch(60, "7.41", datetime(2026, 3, 24, tzinfo=UTC)),
        Patch(59, "7.40", None),
    ]
    assert upsert_patches(db_conn, patches) == 2  # type: ignore[arg-type]
    db_conn.commit()  # type: ignore[attr-defined]

    # Re-upsert one with a changed name → update in place, no duplicate row.
    upsert_patches(db_conn, [Patch(60, "7.41c", None)])  # type: ignore[arg-type]
    db_conn.commit()  # type: ignore[attr-defined]

    name = db_conn.execute(  # type: ignore[attr-defined]
        "SELECT name FROM patches WHERE patch_id = 60"
    ).fetchone()[0]
    count = db_conn.execute("SELECT count(*) FROM patches").fetchone()[0]  # type: ignore[attr-defined]
    assert name == "7.41c"
    assert count == 2
