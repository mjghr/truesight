"""CLI entry point: ``python -m truesight.ingestion --limit 1000``."""

from __future__ import annotations

import argparse
import logging

from truesight.config import settings
from truesight.ingestion.db import connect
from truesight.ingestion.opendota import OpenDotaClient
from truesight.ingestion.pipeline import ingest_pro_matches


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="truesight.ingestion",
        description="Ingest professional Dota 2 matches from OpenDota into Postgres.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=1000,
        help="number of NEW pro matches to ingest; already-stored matches are "
        "skipped without re-fetching (default: 1000)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="logging level (default: INFO)",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=args.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    with (
        OpenDotaClient(
            base_url=settings.opendota_base_url,
            api_key=settings.opendota_api_key,
            per_minute=settings.requests_per_minute,
        ) as client,
        connect() as conn,
    ):
        result = ingest_pro_matches(client, conn, limit=args.limit)

    print(
        f"Done: {result.stored} new matches stored, {result.skipped} skipped, "
        f"{result.failed} failed, {result.skipped_existing} already-had (skipped "
        f"without fetch), {result.heroes} heroes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
