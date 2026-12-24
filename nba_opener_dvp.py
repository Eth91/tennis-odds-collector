#!/usr/bin/env python3
"""Adds the matchup as Pickz showed it that day to opener_study.json's records: the opponent's defense-vs-position rank
for the player's group (rank_tables_blend, games before the date; 1 = toughest, teams = softest), its overall defense
rank and the pace factor. Read-only on the stores; rewrites the json in place.
    nice python3 nba_opener_dvp.py /home/ubuntu/nba-logs/opener_study.json
"""
import json
import sys
from pathlib import Path

import nba_matchup as MU
import nba_research as R


def main(path):
    doc = json.loads(Path(path).read_text())
    recs = doc["records"]
    m = MU.connect(MU.DB)
    season = R.season_of(recs[0]["date"])
    S, S_prev = MU.Season(m, season), MU.Season(m, R.prev_season(season))
    games = {g: (h, a) for g, h, a in m.execute("SELECT gid, home, away FROM games WHERE season=?", (season,))}
    team = {(g, p): t for g, p, t in m.execute(
        "SELECT p.gid, p.pid, p.team FROM player_games p JOIN games g ON g.gid=p.gid WHERE g.season=?", (season,))}
    tables = {}
    for i, r in enumerate(recs):
        d = r["date"]
        if d not in tables:
            tables[d] = R.rank_tables_blend(S, S_prev, m, d)
            if len(tables) % 10 == 0:
                print(f"  {len(tables)} days, {i}/{len(recs)}", flush=True)
        t = team.get((r["gid"], r["pid"]))
        h, a = games.get(r["gid"], (None, None))
        opp = a if t == h else h
        rt, grp = tables[d], S.group(r["pid"], d)
        mk = R.MATCHUP_KEY.get(r["stat"])
        r["team"], r["opp"], r["teams"] = t, opp, rt.get("teams")
        r["dvp_rank"] = rt["dvp"][grp][r["stat"]].get(opp) if grp and mk and rt.get("teams") else None
        r["def_rank"] = (rt.get("def") or {}).get(opp)
        try:
            r["pace"] = round(S.factors(opp, d, r["pid"])[0], 3)
        except Exception:
            r["pace"] = None
    Path(path).write_text(json.dumps(doc))
    print("done", sum(1 for r in recs if r["dvp_rank"] is not None), "of", len(recs), "with a DvP rank")


if __name__ == "__main__":
    main(sys.argv[1])
