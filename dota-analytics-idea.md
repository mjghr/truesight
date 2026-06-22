# Dota 2 Match Analytics & Win Prediction

## The idea

A long-term project: ingest professional Dota 2 match data, build a
win-probability model from draft and early-game stats, and eventually serve
predictions behind a fast API. Meant to grow over time in phases rather than
be a short-lived weekend build — similar in spirit to ChizDB or CtLog.

## Why this one

- Real, non-trivial domain (drafts, hero synergy, meta shifts across
  patches) instead of another CRUD app or to-do clone.
- Covers the full lifecycle of a data product: ingestion → storage →
  feature engineering → ML → serving.
- Deliberately mixes Python (data/ML) and Go (serving) instead of staying
  in one language.
- Genuinely interesting if you're already into Dota 2 esports — much
  easier to stay motivated on a long-term project tied to something you
  actually care about.

## Data source

[OpenDota API](https://docs.opendota.com/) — free tier, 50,000 calls/month,
60 requests/minute, no API key required to get started. Good enough to pull
thousands of professional matches without paying anything.

## Stack

**Phase 1 — Ingestion (Python)**
- `requests`/`httpx` for hitting the OpenDota API
- PostgreSQL for storage (you already know it well from Afrona/the salon
  platform)
- Raw SQL via `psycopg`, no ORM — full control over the analytics queries
  you'll want later, and the schema is fairly fixed anyway

**Phase 2 — Modeling (Python)**
- `pandas` for feature engineering (draft composition, pick order,
  early-game economy deltas)
- `scikit-learn` / `XGBoost` for a baseline win-probability model
- `PyTorch` only later, if you go for a sequence model over game-state
  snapshots (stretch goal — live win-probability during a match, not just
  from the draft)

**Phase 3 — Serving (Go)**
- Wraps the trained model behind a Go API (likely via ONNX export, or a
  small Python inference sidecar if that's awkward)
- Caching and rate limiting in front of it — this is the part that ties
  back into your distributed-systems experience from ChizDB

**Infra**
- Postgres, locally or on one of the servers you already manage
- Docker Compose for local dev, if/when you want it

## Stretch goals

- Live win-probability updates during a match, not just from the draft
- A "draft assistant" suggesting picks based on hero synergy/counter data
- Reuse the CtLog Kafka pipeline for ingestion if volume ever justifies it

## Rough roadmap

1. Pull a real batch of matches (1000+) into Postgres, sanity-check the data
2. Build the first feature set: draft composition + pick order → win
   probability
3. Train and backtest a baseline model, with patch-aware splits (the meta
   shifts, so random splits would be misleading)
4. Decide ONNX export vs. Python inference sidecar for serving
5. Build the Go `/predict` endpoint with caching
6. Optional: minimal dashboard for meta trends and hero win rates by patch
