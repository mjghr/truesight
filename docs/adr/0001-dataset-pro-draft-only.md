# ADR 0001: Predict from professional matches, draft data only

- **Status:** accepted
- **Date:** 2026-06-23

## Context

The model can be trained on different data with very different difficulty and
meaning:

- **Pro matches, draft-only** — purest framing ("who wins from the draft?").
  But pro teams are evenly matched and draft against each other, so the draft
  signal is weak: realistic accuracy ceiling ~55–60%.
- **High-MMR public matches** — far more data and wider skill gaps, so higher
  achievable accuracy, but a different (easier) problem and less aligned with
  pro esports.
- **Pro + early-game features** — adds in-game state (gold/xp deltas) for higher
  accuracy, but it's no longer *draft* prediction and requires *parsed* matches,
  which are a rate-limited subset of OpenDota.

## Decision

v1 targets **professional matches, using draft data only** (hero picks/bans and
pick order). Success is defined as a **rigorously evaluated, leakage-free
model**, not a high headline accuracy.

## Consequences

- We accept a modest accuracy ceiling. The README and modeling docs state this
  up front so the result reads as honest, not as a failure.
- Evaluation rigor (temporal/patch-aware splits, leakage guard, baseline-vs-model
  comparison) becomes *the* deliverable and the main resume signal.
- Pro match volume is limited (low thousands/year); per-patch slicing will be
  data-thin. Mitigation if needed: pool adjacent patches. Revisit in Phase 3.
- The "live win probability" and pub-match directions are explicitly out of
  scope for v1 (possible future ADRs).

## Alternatives considered

- **High-MMR pubs** — easier and higher-accuracy, but less interesting to the
  author and a weaker "judgment" story.
- **Pro + early-game** — higher ceiling but changes the problem and adds a
  harder, rate-limited data dependency (parsed matches).
