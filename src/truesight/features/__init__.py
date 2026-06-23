"""Phase 2 — draft feature engineering.

Turns stored drafts into the modeling matrix. The hard rule (ADR 0001): every
feature here must be knowable at *draft time*. Match outcome is used only as the
label, never as an input feature.
"""
