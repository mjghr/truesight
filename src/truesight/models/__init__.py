"""Phase 3 — win-probability models.

A logistic-regression baseline and an XGBoost model over the draft features,
evaluated on a **temporal** split (train on earlier matches, test on later) so
no future match leaks into training. Metrics are a reported artifact, never a
CI pass/fail gate (see CLAUDE.md).
"""
