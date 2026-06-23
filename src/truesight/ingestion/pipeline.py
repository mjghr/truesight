"""Ingestion orchestration: OpenDota → parse → Postgres."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx
import psycopg

from truesight.ingestion.loader import upsert_heroes, upsert_match, upsert_patches
from truesight.ingestion.models import parse_hero, parse_match, parse_patch
from truesight.ingestion.opendota import OpenDotaClient
from truesight.ingestion.schema import apply_schema

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IngestResult:
    """Summary of an ingestion run."""

    heroes: int
    stored: int  # matches with a full draft, written to the DB
    skipped: int  # matches fetched but lacking a usable draft
    failed: int  # matches that could not be fetched (after retries)
    skipped_existing: int  # ids already in the DB — skipped without a fetch


def _existing_match_ids(conn: psycopg.Connection) -> set[int]:
    """All match ids already stored, so we can skip re-fetching their detail."""
    rows = conn.execute("SELECT match_id FROM matches").fetchall()
    return {int(r[0]) for r in rows}


def ingest_heroes(client: OpenDotaClient, conn: psycopg.Connection) -> int:
    """Refresh hero reference data. Returns rows written."""
    heroes = [parse_hero(h) for h in client.get_heroes()]
    written = upsert_heroes(conn, heroes)
    logger.info("upserted %d heroes", written)
    return written


def ingest_patches(client: OpenDotaClient, conn: psycopg.Connection) -> int:
    """Refresh patch reference data (index → version). Returns rows written."""
    patches = [parse_patch(p) for p in client.get_patches()]
    written = upsert_patches(conn, patches)
    logger.info("upserted %d patches", written)
    return written


def ingest_pro_matches(
    client: OpenDotaClient, conn: psycopg.Connection, limit: int
) -> IngestResult:
    """Ingest up to ``limit`` *new* pro matches with their drafts.

    ``limit`` counts only matches not already stored: ids already in the DB are
    skipped *without* the expensive per-match detail fetch, so re-running quickly
    adds new matches instead of re-downloading the ones already collected.

    Matches without a full 10-pick draft (old/unparsed) are skipped — they are
    unusable for a draft-only model. The schema is ensured up front so the
    pipeline is safe to run against an empty database.
    """
    apply_schema(conn)
    heroes = ingest_heroes(client, conn)
    ingest_patches(client, conn)

    existing = _existing_match_ids(conn)
    stored = 0
    skipped = 0
    failed = 0
    skipped_existing = 0
    for match_id in client.iter_pro_match_ids():
        if stored + skipped + failed >= limit:
            break  # processed `limit` new matches
        if match_id in existing:
            skipped_existing += 1
            continue  # already have it — don't spend a detail request
        try:
            data = client.get_match(match_id)
        except httpx.HTTPError as exc:
            # One match failing (after the client's own retries) must not abort
            # the whole run — log it and move on. Re-running resumes safely.
            failed += 1
            logger.warning("fetch failed for match %d, skipping: %s", match_id, exc)
            continue
        match = parse_match(data)
        if not match.has_full_draft:
            skipped += 1
            logger.debug("skipping match %d: incomplete draft", match_id)
            continue
        upsert_match(conn, match, raw=data)
        existing.add(match_id)  # guard against duplicate ids within the feed
        stored += 1

    logger.info(
        "ingest complete: stored=%d skipped=%d failed=%d skipped_existing=%d",
        stored,
        skipped,
        failed,
        skipped_existing,
    )
    return IngestResult(
        heroes=heroes,
        stored=stored,
        skipped=skipped,
        failed=failed,
        skipped_existing=skipped_existing,
    )
