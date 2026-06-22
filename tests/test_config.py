"""Tests for configuration loading.

Phase 0 sanity tests: prove the scaffold (imports, settings, env override)
works end to end so CI has something real to run.
"""

from __future__ import annotations

import pytest

from dota_predictor import __version__
from dota_predictor.config import Settings


def test_version_is_set() -> None:
    assert __version__ == "0.1.0"


def test_defaults() -> None:
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.opendota_base_url.startswith("https://")
    assert s.requests_per_minute == 60
    assert s.random_seed == 42


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOTA__REQUESTS_PER_MINUTE", "30")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.requests_per_minute == 30


def test_requests_per_minute_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, requests_per_minute=0)  # type: ignore[call-arg]
