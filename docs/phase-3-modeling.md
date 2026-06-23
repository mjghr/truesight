# Phase 3 — Win-probability models

Trains a logistic-regression baseline and an XGBoost model on the draft
features, evaluated on a **temporal** split (train on earlier matches, test on
later) so no future match leaks into training. Metrics are a reported artifact,
never a CI pass/fail gate (see CLAUDE.md / ADR 0001).

## How to run

```bash
uv run python -m truesight.ingestion --limit 0   # populate heroes + patches refs
uv run python -m truesight.models                 # train + print metrics
uv run python -m truesight.models --test-frac 0.25
```

## Models

- **logreg** — L2-regularized logistic regression on the signed hero one-hot
  matrix. Interpretable: each hero gets a weight (≈ its contribution to a
  Radiant win). The honest floor.
- **xgboost** — gradient-boosted trees over the same features; can capture hero
  interactions (synergy/counter) the linear model cannot.

Both seeded from `settings.random_seed` for reproducibility. Split is
chronological (`models/split.py`); metrics in `models/evaluate.py`.

## Results (994 matches, patch 7.41, seed 42, test_frac 0.2)

`train=795  test=199  split_time=2026-06-09`

| model    | accuracy | ROC AUC | log loss | Brier |
| -------- | -------- | ------- | -------- | ----- |
| baseline (majority) | 0.5075 | — | 0.693\* | — |
| logreg   | 0.5075   | 0.5262  | 0.7567   | 0.2776 |
| xgboost  | 0.4925   | 0.5284  | 0.7528   | 0.2751 |

\* log loss of always predicting p = 0.5.

### Honest interpretation

- **The draft carries only a faint signal in pro play.** ROC AUC ≈ 0.53 is just
  above chance (0.50); accuracy sits at/below the majority baseline. This is the
  expected outcome for draft-only prediction on evenly-matched pro teams (ADR
  0001), here at the low end because the data is small (≈800 training matches,
  one patch) and the feature space is large and sparse (127 heroes).
- **Both models' log loss (0.75) is *worse* than predicting 0.5 for everyone
  (0.693)** — the signature of overconfidence on noise. Accuracy alone would
  hide this; log loss exposes it. A model this weak should hedge toward the base
  rate.
- **Not a bug.** On synthetic data with real signal the same pipeline reaches
  ROC AUC > 0.6 (`tests/models/test_train.py`), so ~0.53 on real pro drafts is
  the data talking, not the code. For comparison, published draft-only models
  reach ~0.60–0.63 — but on *public* matches (wide skill gaps) with tens of
  thousands of games.

The deliverable of v1 is a **rigorous, leakage-free pipeline with an honestly
reported result** — a defensible 0.53 over a suspicious 0.95.

## What would move the number (future work)

The current model is a *bag of 10 heroes*: it ignores Dota's actual draft
structure. The highest-value next steps (see ROADMAP):

1. **More data + multi-patch** — the single biggest lever; sharpens every hero
   weight and enables real patch-aware splits.
2. **Role / position composition features** — Dota has 5 positions (pos 1–5).
   Ingest hero roles and encode composition (carry/support counts, role balance,
   role conflicts like two hard carries). Low-dimensional and encodes real
   strategic structure a bag-of-heroes can't.
3. **Pick-order / reactivity features** — first-pick vs counter-pick; the draft
   is a live, reactive sequence, not a set.
4. **Hero embeddings / sequence models** — learn role similarity & flexibility
   from data; model the draft as a sequence (also the basis for a draft
   assistant). Data-hungry; later.

## Tests

- `test_split.py` — temporal split: chronological, no future leak, size/validation.
- `test_evaluate.py` — metric correctness on toy inputs (perfect/worst/baseline).
- `test_train.py` — report structure, logreg determinism, and that the pipeline
  *does* learn a real synthetic signal (guards against silent breakage).
- Accuracy is **never** asserted on real data — it's reported, not gated.
