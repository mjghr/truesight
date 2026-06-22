# Application image. Fleshed out in Phase 4 (serving) when there is a FastAPI
# app to run; kept here as the build skeleton so the layout is settled early.
FROM python:3.12-slim

# Install uv (fast, reproducible installs from the lockfile).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first for better layer caching.
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev

# Phase 4 will set the real entrypoint, e.g.:
# CMD ["uv", "run", "uvicorn", "dota_predictor.serving.app:app", "--host", "0.0.0.0", "--port", "8000"]
CMD ["uv", "run", "python", "-c", "import dota_predictor; print(dota_predictor.__version__)"]
