# Dota 2 Win Predictor

Win-probability model for **professional** Dota 2 matches, predicted from
**draft data alone** (hero picks/bans and pick order). Built as a complete,
honestly-evaluated ML project: ingestion → features → model → serving.

> **Scope note (read this).** Predicting pro-match outcomes from the draft is
> intentionally hard — pro teams are evenly matched and draft against each
> other, so the realistic accuracy ceiling is modest (~55–60%). The goal is a
> *rigorously evaluated* model with no data leakage, not an impressive-looking
> number. See [docs/adr/0001-dataset-pro-draft-only.md](docs/adr/0001-dataset-pro-draft-only.md).

## Status

| Phase | What | State |
| ----- | ---- | ----- |
| 0 | Foundation: tooling, CI, tests, docs, Docker | ✅ in progress |
| 1 | Ingestion: OpenDota → Postgres | ⏳ |
| 2 | Features: draft composition + pick order | ⏳ |
| 3 | Modeling: logreg baseline → XGBoost, patch-aware splits | ⏳ |
| 4 | Serving: FastAPI `/predict` + Docker | ⏳ |

## Quickstart

```bash
uv sync --dev              # create venv + install deps from the lockfile
uv run pytest              # run tests
uv run ruff check .        # lint
uv run mypy                # type-check
uv run pre-commit install  # enable pre-commit hooks (once)

docker compose up -d db    # local Postgres (used from Phase 1)
cp .env.example .env       # local config (gitignored)
```

## Layout

```
src/dota_predictor/   # library code (one subpackage per phase as we go)
tests/                # pytest suite (mirrors src/)
docs/                 # one summary doc per phase + ADRs
docs/adr/             # architecture decision records
.github/workflows/    # CI
```

## Conventions

- **Git:** GitHub Flow — protected `main`, one feature branch per phase,
  [Conventional Commits](https://www.conventionalcommits.org/), squash-merge via PR.
- **Docs:** one `docs/phase-N-*.md` summary per phase + an ADR for each real
  decision.
- **Quality:** ruff + mypy (strict) + pytest, enforced in CI on every PR.
- Data and model artifacts are **not** committed — they are re-fetchable /
  reproducible. See `.gitignore`.
