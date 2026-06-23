"""Phase 1 — ingestion: pull pro matches from OpenDota into Postgres.

Public surface:

- :class:`~truesight.ingestion.opendota.OpenDotaClient` — rate-limited API client.
- :func:`~truesight.ingestion.models.parse_match` — raw JSON → typed ``Match``.
- :func:`~truesight.ingestion.pipeline.ingest_pro_matches` — orchestration.
"""
