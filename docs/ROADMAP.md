# Roadmap & future directions

TrueSight v1 is a deliberately small, *finishable* core: pro-match ingestion →
draft features → a baseline win-probability model → a simple `/predict` API.
**Ship v1 before starting anything below.** A finished, honestly-evaluated v1
beats a half-built platform — these are deferred on purpose, not forgotten.

## v1 (current scope — finish this first)

Phase 0 Foundation ✅ · Phase 1 Ingestion · Phase 2 Features · Phase 3 Modeling
(logreg baseline → XGBoost, temporal/patch-aware eval) · Phase 4 Serving.

## Future directions (post-v1, pick ONE at a time)

### Extensions of the draft model
- **Draft assistant / pick recommender** — given picks so far, suggest the next
  pick that most raises win probability. Highest "wow" per effort; reuses the
  v1 model. Turns a predictor into a tool.
- **Meta-trends dashboard** — per-patch contest rate, ban rate, pick win-rate,
  hero tier list (descriptive analytics; data already in `draft_events`).
  Cheap, visual, strong portfolio piece.
- **Synergy/counter embeddings (factorization machines)** — principled pairwise
  modeling once enough match history exists for pair counts to be meaningful.

### The big stretch
- **Live in-game win probability** — sequence model over per-minute game-state
  snapshots, not just the draft. Different, harder project (parsed/timeseries
  data, PyTorch). The original stretch goal.

### Leverages backend / distributed-systems strengths
- **Go `/predict` at scale** — caching + rate limiting in front of the model
  (ONNX export or a Python inference sidecar). Ties to ChizDB experience.
- **Continuous ingestion + per-patch retraining** — scheduled pipeline that
  keeps pulling new matches and retrains as the meta shifts; could reuse the
  CtLog Kafka pipeline if volume justifies it.
- **Team/player-strength layer** — a separate model incorporating who is
  actually playing, combined with the draft-only model.

## Guardrails that must survive any expansion
- No data leakage (draft-time-only features for the draft model).
- Temporal / patch-aware splits only — never random.
- Don't gate CI on model accuracy; report it as an artifact.
