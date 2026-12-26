"""docs/nba_pace.json: every NBA team's pace rank (1 = the fastest) this season and as last season finished,
{season: {team: rank}}. The page's Pace filter reads it only while the payload has no pace ranks of its own
(nba_research's ranks[date]["pace"]), i.e. on Beta before the filter is live. Read-only on the matchup store.
    python3 nba_pace.py --db ~/nba-engine/nba_matchup.sqlite --out /home/ubuntu/tennis-odds-collector/docs
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

import nba_matchup as MU
import nba_research as RS


def tables(con):
    """{season: {team: rank}} for the newest season in the store and the one before it."""
    season = con.execute("SELECT MAX(season) FROM games").fetchone()[0]
    return {s: RS.pace_ranks(MU.Season(con, s), "9999-12-31") for s in (season, RS.prev_season(season))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True, timeout=60)
    t = tables(con)
    tmp = Path(a.out) / ".nba_pace.json.tmp"
    tmp.write_text(json.dumps(t, separators=(",", ":")))
    os.replace(tmp, Path(a.out) / "nba_pace.json")
    print("nba_pace:", {s: len(v) for s, v in t.items()})
