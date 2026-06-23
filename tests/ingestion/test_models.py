"""Pure parsing tests — no network, no database."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from truesight.ingestion.models import parse_draft, parse_hero, parse_match


def test_parse_match_core_fields(match_detail: dict[str, Any]) -> None:
    match = parse_match(match_detail)
    assert match.match_id == 7600000001
    assert match.radiant_win is True
    assert match.start_time == datetime(2023, 11, 14, 22, 13, 20, tzinfo=UTC)
    assert match.patch == 56


def test_parse_match_prefers_nested_team_and_league_names(
    match_detail: dict[str, Any],
) -> None:
    match = parse_match(match_detail)
    assert match.radiant_name == "PSG.LGD"
    assert match.dire_name == "Team Spirit"
    assert match.league_name == "The International 2024"


def test_parse_draft_is_ordered_and_typed(match_detail: dict[str, Any]) -> None:
    draft = parse_draft(match_detail)
    assert [e.order for e in draft] == list(range(14))
    picks = [e for e in draft if e.is_pick]
    assert len(picks) == 10


def test_has_full_draft_true_for_complete_match(match_detail: dict[str, Any]) -> None:
    assert parse_match(match_detail).has_full_draft is True


def test_has_full_draft_false_when_picks_missing(match_detail: dict[str, Any]) -> None:
    match_detail["picks_bans"] = match_detail["picks_bans"][:4]  # bans only
    assert parse_match(match_detail).has_full_draft is False


def test_parse_draft_empty_when_absent() -> None:
    assert parse_draft({"match_id": 1}) == ()


def test_parse_match_falls_back_to_flat_team_names() -> None:
    data = {
        "match_id": 5,
        "start_time": 1700000000,
        "radiant_win": False,
        "radiant_name": "Flat Radiant",
        "dire_name": "Flat Dire",
    }
    match = parse_match(data)
    assert match.radiant_name == "Flat Radiant"
    assert match.dire_name == "Flat Dire"
    assert match.draft == ()


def test_parse_hero() -> None:
    hero = parse_hero(
        {"id": 1, "name": "npc_dota_hero_antimage", "localized_name": "Anti-Mage"}
    )
    assert hero.hero_id == 1
    assert hero.localized_name == "Anti-Mage"
