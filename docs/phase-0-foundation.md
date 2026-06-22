# Phase 0 — Foundation

**Goal:** a clean, tested, CI-backed project skeleton so every later phase
inherits good defaults instead of bolting them on. No ML yet — this is the
ground everything stands on.

## What was built

| Area | Files | Notes |
| ---- | ----- | ----- |
| Packaging | `pyproject.toml`, `.python-version` | uv project, `src/` layout, Python 3.12 |
| Config | `src/dota_predictor/config.py`, `.env.example` | typed settings (pydantic-settings), `DOTA__` prefix |
| Tests | `tests/test_config.py` | sanity tests so CI runs something real |
| Lint/type | ruff + mypy config in `pyproject.toml` | strict mypy |
| CI | `.github/workflows/ci.yml` | ruff lint + format check + mypy + pytest on every PR |
| Pre-commit | `.pre-commit-config.yaml` | mirrors CI locally |
| Infra | `docker-compose.yml`, `Dockerfile` | Postgres now; app image skeleton for Phase 4 |
| Docs | `docs/`, `docs/adr/` | this summary + ADR 0001 (dataset), 0002 (tooling) |
| Agent | `.claude/settings.json`, `CLAUDE.md` | permission allowlist, project guide |

## How to run

```bash
uv sync --dev
uv run pytest        # tests + coverage
uv run ruff check .  # lint
uv run mypy          # type-check
```

## Decisions

- Dataset = pro matches, draft-only — [ADR 0001](adr/0001-dataset-pro-draft-only.md).
- Toolchain = uv / ruff / mypy / pytest — [ADR 0002](adr/0002-tooling.md).
- Data and model artifacts are gitignored (re-fetchable / reproducible).
- CI does **not** gate on model accuracy — that's a reported artifact, not a test.

## Definition of done

- [x] `uv sync` works; repo installs cleanly
- [x] tests pass locally
- [x] ruff + mypy clean
- [x] CI workflow present
- [ ] merged to `main` via PR (after first push to remote)

## Next: Phase 1 — Ingestion

OpenDota API client (rate-limit aware) + Postgres schema + idempotent loader,
with tests against a Postgres service in CI.
