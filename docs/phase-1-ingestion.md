# Phase 1 — Ingestion

**Goal:** pull professional matches (with their drafts) from the OpenDota API
into Postgres, idempotently and within the free-tier rate limit, so later
phases have a clean, queryable dataset.

## What was built

`src/truesight/ingestion/`:

| Module | Responsibility |
| ------ | -------------- |
| `models.py` | Typed domain models (`Match`, `DraftEvent`, `Hero`) + **pure** parsers (`parse_match`, `parse_draft`, `parse_hero`). No I/O — fully unit-tested. |
| `opendota.py` | `OpenDotaClient` (httpx) + `RateLimiter`. Pagination via `iter_pro_match_ids`. Retries transient errors (timeouts, network drops, 429/5xx) with exponential backoff; non-retryable errors (e.g. 404) raise at once. Clock/sleep/HTTP all injectable for tests. |
| `schema.py` | Idempotent DDL (`CREATE TABLE IF NOT EXISTS`) for `matches`, `draft_events`, `heroes` + indexes for temporal/patch queries. |
| `db.py` | `connect()` context manager (psycopg 3). |
| `loader.py` | Idempotent `upsert_match` (replaces a match's draft atomically) and `upsert_heroes`. |
| `pipeline.py` | `ingest_pro_matches` — orchestrates schema → heroes → matches; skips matches lacking a full 10-pick draft; tolerates per-match fetch failures (counts `failed`, keeps going) since each match commits independently and re-runs resume. |
| `__main__.py` | CLI: `python -m truesight.ingestion --limit N`. |

## Data model

- **`matches`** — identity, `start_time`, `radiant_win` (the label), patch,
  league/team metadata, and the full `raw` JSONB payload (so matches can be
  re-parsed later without re-fetching).
- **`draft_events`** — one row per pick/ban (`ord`, `is_pick`, `team`,
  `hero_id`), PK `(match_id, ord)`. This is the only data the model may learn
  from.
- **`heroes`** — id → name reference data.

## Design decisions

- **Idempotent by construction.** `upsert_match` upserts the row and
  delete-then-inserts the draft inside one transaction, so re-running ingestion
  converges to the same state. Verified by `test_upsert_match_is_idempotent`.
- **Skip incomplete drafts.** Only matches with 5 picks per side are stored;
  old/unparsed matches are counted as `skipped`. Keeps the dataset model-ready.
- **No leakage at the source.** Post-game fields (duration, etc.) are stored for
  QA but the draft is isolated in its own table; features (Phase 2) read only
  `draft_events`.
- **Rate limiting is deterministic and testable** — a min-interval limiter with
  injectable clock, so tests assert spacing without real sleeps.

## How to run

```bash
# local Postgres: either `docker compose up -d db`, or an existing local
# Postgres with a `dota` role + `dota` database. Set the URL if non-default:
export DOTA__DATABASE_URL=postgresql://dota:dota@127.0.0.1:5432/dota

uv run python -m truesight.ingestion --limit 1000
```

## Tests

- **Pure** (`test_models.py`, `test_opendota.py`) — parsing, pagination,
  rate-limiter spacing, API-key handling, HTTP errors. Mock transport, fake
  clock; no network.
- **DB** (`test_loader.py`, marked `db`) — upsert correctness, idempotency,
  pipeline skip behavior. Auto-skipped when no DB is reachable.
- **Test isolation:** DB tests run against a **separate** `<dbname>_test`
  database (derived from `DOTA__DATABASE_URL`), created automatically on first
  use. The suite truncates that DB, never the real dataset DB — so `pytest` can
  never wipe ingested data. Locally this needs the role to have `CREATEDB`
  (`ALTER ROLE dota CREATEDB`); CI's superuser already does.
- CI provisions a Postgres service so the `db` tests run on every PR.

## Verification

A live run against OpenDota ingested 127 heroes + real pro matches; DB check
confirmed exactly 10 picks per stored match, with team names, patch, and
`radiant_win` populated.

## Definition of done

- [x] OpenDota client with rate limiting + pagination
- [x] Postgres schema + idempotent loader
- [x] pure + DB tests, Postgres in CI
- [x] live smoke test verified
- [ ] merged to `main` via PR

## Next: Phase 2 — Features

Read `draft_events` → engineer draft-only features (hero one-hot per side, pick
order, simple synergy/counter signals) into a model-ready table/frame, with a
leakage-guard test asserting only draft-time data is used.
