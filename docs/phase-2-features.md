# Phase 2 — Draft feature engineering

Turns stored drafts into the modeling dataset, plus a descriptive hero
meta-stats view. Everything here obeys the leakage rule (ADR 0001): features
use **only draft-time information**; the outcome is the label, never an input.

## What it produces

### The modeling dataset (`features/dataset.py`)
`build_dataset(conn) -> Dataset` returns three aligned, chronologically-ordered
objects (indexed by `match_id`, ordered by `start_time`):

- **`X`** — a signed hero one-hot matrix, one row per match, one column per hero
  (`hero_<id>`): `+1` if Radiant picked the hero, `-1` if Dire picked it, `0`
  otherwise. On the real data this is `(994, 127)`.
- **`y`** — `radiant_win` as 0/1.
- **`meta`** — `start_time`, `patch`, `leagueid`: used for splitting and
  analysis, **never** fed to the model.

Why this encoding: a logistic regression on `X` learns a per-hero contribution
to Radiant's win probability (≈ hero strength on a side); tree models pick up
hero interactions (synergy/counter) on top. Columns are defined from the full
`heroes` table so every match shares the same feature space.

### Hero meta-stats (`features/meta_stats.py`)
`hero_meta_stats(conn)` returns per-hero `picks`, `bans`, `contest`,
`pick_rate`, `ban_rate`, `contest_rate`, and `pick_winrate`, sorted by contest
rate. This is **analytics, not prediction** — and unlike the win model, contest
rate is a robust measure of hero value (every match votes, no selection bias).

## How to run

```bash
uv run python -m truesight.features            # dataset shape + top heroes
uv run python -m truesight.features --top 30
```

## Results on the current data (994 matches, 1 patch)

- Dataset: `X=(994, 127)`, Radiant win-rate `0.5392` (the baseline to beat).
- Most contested hero: **Snapfire** (78% contest, 504 bans).
- **Lone Druid** illustrates the selection-bias point from the design notes:
  410 bans, only 41 picks, but a 0.634 win-rate when it slips through. The win
  model barely sees such heroes; the contest-rate view surfaces them. This is
  exactly why "hottest heroes" (contest rate) and "who wins this match" (picks)
  are kept as **separate** outputs.

## Tests

- **Pure** (`test_dataset.py`) — signed one-hot correctness, stable columns,
  empty-draft handling.
- **Leakage guard** (the test that keeps the project honest): asserts `X`
  contains only `hero_` columns (no `radiant_win`/`duration`/`start_time`/etc.),
  and that **flipping the label changes no feature value** — proving `X` is
  computed independently of the outcome.
- **Meta-stats** (`test_meta_stats.py`) — pick/ban counts, win-rate, NaN
  win-rate for never-picked heroes, contest-rate ordering.
- DB-backed tests use the isolated `<dbname>_test` database (see CLAUDE.md).

## Notes / deferred

- **Single patch** in the current data, so Phase 3's temporal split is a
  time-ordered split within one patch (train earlier → test later). Multi-patch
  splits come once more history is ingested.
- **Bans, pick order, and synergy/counter features** are deliberately *not*
  here yet — main effects first, prove them, then add interactions only if they
  earn out-of-sample lift. See ROADMAP and the design discussion.
