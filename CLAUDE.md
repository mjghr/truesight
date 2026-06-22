# CLAUDE.md — project guide for Claude Code

Win-probability model for professional Dota 2 matches from **draft data only**.
Python project managed with **uv**. Read this before making changes.

## Commands

```bash
uv sync --dev                 # install deps (from uv.lock)
uv add <pkg>                  # add a runtime dep (updates pyproject + lock)
uv add --dev <pkg>            # add a dev dep
uv run pytest                 # tests (with coverage)
uv run pytest tests/test_x.py # a single test file
uv run ruff check . --fix     # lint + autofix
uv run ruff format .          # format
uv run mypy                   # type-check (strict)
docker compose up -d db       # local Postgres
```

Run `ruff`, `mypy`, and `pytest` before committing — CI runs all three and
gates the PR.

**DB tests use a separate `<dbname>_test` database** (derived from
`DOTA__DATABASE_URL`), created automatically — `pytest` never touches the real
dataset DB. Locally the role needs `CREATEDB` (`ALTER ROLE dota CREATEDB`).

## Architecture

Phased build; each phase is a subpackage under `src/truesight/`:

- `config.py` — typed settings (pydantic-settings, `DOTA__` env prefix).
- **Phase 1** `ingestion/` — OpenDota client + Postgres loader.
- **Phase 2** `features/` — draft feature engineering (pandas).
- **Phase 3** `models/` — baseline + XGBoost, patch-aware temporal split, eval.
- **Phase 4** `serving/` — FastAPI `/predict`.

## Hard rules

- **No data leakage.** A feature is allowed only if it is knowable at draft
  time (hero picks/bans, pick order). Never use post-game data (gold, duration,
  tower state, outcome). There is a leakage-guard test — keep it passing.
- **Temporal splits only.** Never random-split matches for evaluation; later
  matches must not leak into training of earlier ones. Patch-aware where
  possible. See ADR 0001.
- **Seed everything** (`settings.random_seed`) so metrics are reproducible.
- **Never commit data or model artifacts** — they're gitignored and
  re-creatable. Commit fetch scripts and small test fixtures instead.
- **Don't gate CI on model accuracy** — it's a reported artifact, not a
  pass/fail test. Test deterministic code; report metrics.

## Git conventions

- GitHub Flow: branch off `main` as `feat/phase-N-...`, `fix/...`, `docs/...`.
- Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`, `ci:`).
- One PR per phase; squash-merge. `git push` is denied to Claude by default —
  the user pushes.

## Docs

Every phase ends with a `docs/phase-N-*.md` summary (what, how, how to run,
results). Every real decision gets an ADR in `docs/adr/`.
