"""Typed domain models + pure parsers for OpenDota responses.

These functions are deliberately free of I/O so they can be unit-tested against
JSON fixtures without a network or database. Parsing is tolerant: pro-match
detail responses vary in completeness, so optional fields default to ``None``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class Hero:
    """A Dota 2 hero (reference data)."""

    hero_id: int
    name: str  # internal name, e.g. "npc_dota_hero_antimage"
    localized_name: str  # display name, e.g. "Anti-Mage"


@dataclass(frozen=True, slots=True)
class Patch:
    """A game patch (reference data): version name + release time."""

    patch_id: int  # OpenDota patch index, matches ``Match.patch``
    name: str  # version string, e.g. "7.41"
    released_at: datetime | None


@dataclass(frozen=True, slots=True)
class DraftEvent:
    """A single pick or ban in a match's draft."""

    order: int  # sequence within the draft (0-based)
    is_pick: bool  # True = pick, False = ban
    team: int  # 0 = radiant, 1 = dire
    hero_id: int


@dataclass(frozen=True, slots=True)
class Match:
    """A professional match with its draft.

    ``draft`` holds only draft-time information (picks/bans) — the only data the
    model is allowed to learn from. Post-game fields like ``duration`` are kept
    for analysis/QA but must never become model features (see CLAUDE.md).
    """

    match_id: int
    start_time: datetime
    radiant_win: bool
    draft: tuple[DraftEvent, ...]
    duration: int | None = None
    radiant_team_id: int | None = None
    dire_team_id: int | None = None
    radiant_name: str | None = None
    dire_name: str | None = None
    leagueid: int | None = None
    league_name: str | None = None
    series_id: int | None = None
    series_type: int | None = None
    patch: int | None = None
    region: int | None = None
    lobby_type: int | None = None
    game_mode: int | None = None

    @property
    def has_full_draft(self) -> bool:
        """True if the draft has the standard 10 picks (5 per side).

        Captain's Mode pro games draft 10 heroes; matches missing picks (old or
        unparsed) are not usable for the model and are filtered on ingest.
        """
        picks = [e for e in self.draft if e.is_pick]
        radiant = sum(1 for e in picks if e.team == 0)
        dire = sum(1 for e in picks if e.team == 1)
        return radiant == 5 and dire == 5


def _opt_int(value: Any) -> int | None:
    return int(value) if value is not None else None


def _opt_str(value: Any) -> str | None:
    return str(value) if value is not None else None


def parse_hero(data: dict[str, Any]) -> Hero:
    """Parse one entry from the OpenDota ``/heroes`` endpoint."""
    return Hero(
        hero_id=int(data["id"]),
        name=str(data["name"]),
        localized_name=str(data["localized_name"]),
    )


def parse_patch(data: dict[str, Any]) -> Patch:
    """Parse one entry from the OpenDota ``/constants/patch`` endpoint."""
    released = data.get("date")
    return Patch(
        patch_id=int(data["id"]),
        name=str(data["name"]),
        released_at=datetime.fromisoformat(released) if released else None,
    )


def parse_draft(data: dict[str, Any]) -> tuple[DraftEvent, ...]:
    """Parse the ``picks_bans`` array, sorted by draft order.

    Returns an empty tuple when the field is absent or null (unparsed match).
    """
    raw = data.get("picks_bans") or []
    events = [
        DraftEvent(
            order=int(pb["order"]),
            is_pick=bool(pb["is_pick"]),
            team=int(pb["team"]),
            hero_id=int(pb["hero_id"]),
        )
        for pb in raw
    ]
    return tuple(sorted(events, key=lambda e: e.order))


def _nested_name(data: dict[str, Any], *keys: str) -> str | None:
    """Read a nested name field like ``data["league"]["name"]`` safely."""
    node: Any = data
    for key in keys:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return _opt_str(node)


def parse_match(data: dict[str, Any]) -> Match:
    """Parse a ``/matches/{id}`` response into a :class:`Match`.

    Raises ``KeyError`` if the required identity/outcome fields are missing —
    those signal a malformed response we should not silently store.
    """
    return Match(
        match_id=int(data["match_id"]),
        start_time=datetime.fromtimestamp(int(data["start_time"]), tz=UTC),
        radiant_win=bool(data["radiant_win"]),
        draft=parse_draft(data),
        duration=_opt_int(data.get("duration")),
        radiant_team_id=_opt_int(data.get("radiant_team_id")),
        dire_team_id=_opt_int(data.get("dire_team_id")),
        radiant_name=_nested_name(data, "radiant_team", "name")
        or _opt_str(data.get("radiant_name")),
        dire_name=_nested_name(data, "dire_team", "name")
        or _opt_str(data.get("dire_name")),
        leagueid=_opt_int(data.get("leagueid")),
        league_name=_nested_name(data, "league", "name"),
        series_id=_opt_int(data.get("series_id")),
        series_type=_opt_int(data.get("series_type")),
        patch=_opt_int(data.get("patch")),
        region=_opt_int(data.get("region")),
        lobby_type=_opt_int(data.get("lobby_type")),
        game_mode=_opt_int(data.get("game_mode")),
    )
