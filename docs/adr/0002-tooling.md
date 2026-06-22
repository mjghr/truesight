# ADR 0002: Tooling — uv, ruff, mypy, pytest

- **Status:** accepted
- **Date:** 2026-06-23

## Context

We need a Python toolchain that is fast, reproducible, and recognizable on a
resume, without a pile of separate tools.

## Decision

- **uv** for Python version management, virtualenv, dependency resolution, and a
  committed `uv.lock` (reproducible installs).
- **ruff** for linting *and* formatting (one tool, very fast).
- **mypy** in `strict` mode for type checking.
- **pytest** (+ coverage) for tests.
- Uses **Python 3.14** (the installed interpreter); `requires-python = ">=3.12"`
  keeps a portable floor for CI and contributors on older interpreters.
- `src/` layout so the installed package — not the working dir — is what's
  imported and tested.

## Consequences

- Single fast tool for envs/deps; CI uses `astral-sh/setup-uv` with caching.
- Strict mypy adds upfront friction but catches real bugs and reads as senior.
- Per-phase dependencies are added in their phase to keep the foundation lean.

## Alternatives considered

- **Poetry** — mature and popular, but slower and more moving parts than uv.
- **pip + venv + requirements.txt** — simplest, but weaker locking and no
  integrated Python-version management.
