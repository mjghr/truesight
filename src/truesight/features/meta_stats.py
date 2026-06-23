"""Descriptive hero meta stats — the "hottest heroes of the patch" view.

This is analytics, not prediction: contest rate, pick/ban rate, and pick
win-rate per hero. Unlike the win model, contest rate is a *robust* measure of
hero value (every match votes; no selection bias), which is exactly why a
heavily-banned hero shows up here even though the win model barely sees it.
"""

from __future__ import annotations

import pandas as pd
import psycopg


def hero_meta_stats(conn: psycopg.Connection) -> pd.DataFrame:
    """Per-hero meta stats, sorted by contest rate (most contested first).

    Columns: hero, picks, bans, contest, pick_rate, ban_rate, contest_rate,
    pick_winrate (NaN when a hero was never picked). ``contest = picks + bans``
    (a hero is at most one of picked/banned per match), so rates are out of the
    total match count.
    """
    total = conn.execute("SELECT count(*) FROM matches").fetchone()
    total_matches = int(total[0]) if total else 0

    rows = conn.execute(
        "SELECT d.hero_id, d.is_pick, d.team, m.radiant_win "
        "FROM draft_events d JOIN matches m USING (match_id)"
    ).fetchall()
    df = pd.DataFrame(rows, columns=["hero_id", "is_pick", "team", "radiant_win"])

    names = conn.execute("SELECT hero_id, localized_name FROM heroes").fetchall()
    name_df = pd.DataFrame(names, columns=["hero_id", "hero"]).set_index("hero_id")

    if df.empty or total_matches == 0:
        empty = name_df.assign(
            picks=0,
            bans=0,
            contest=0,
            pick_rate=0.0,
            ban_rate=0.0,
            contest_rate=0.0,
            pick_winrate=float("nan"),
        )
        return empty

    picks = df[df["is_pick"]].copy()
    bans = df[~df["is_pick"]]

    # A pick "won" if its side won: Radiant (team 0) & radiant_win, or Dire & not.
    picks["won"] = ((picks["team"] == 0) & picks["radiant_win"]) | (
        (picks["team"] == 1) & ~picks["radiant_win"]
    )

    stats = (
        pd.DataFrame(
            {
                "picks": picks.groupby("hero_id").size(),
                "bans": bans.groupby("hero_id").size(),
                "wins": picks.groupby("hero_id")["won"].sum(),
            }
        )
        .fillna(0)
        .astype(int)
    )

    stats["contest"] = stats["picks"] + stats["bans"]
    stats["pick_rate"] = stats["picks"] / total_matches
    stats["ban_rate"] = stats["bans"] / total_matches
    stats["contest_rate"] = stats["contest"] / total_matches
    stats["pick_winrate"] = (stats["wins"] / stats["picks"]).where(stats["picks"] > 0)

    out = name_df.join(stats, how="right").drop(columns="wins")
    out = out[
        [
            "hero",
            "picks",
            "bans",
            "contest",
            "pick_rate",
            "ban_rate",
            "contest_rate",
            "pick_winrate",
        ]
    ]
    return out.sort_values("contest_rate", ascending=False)
