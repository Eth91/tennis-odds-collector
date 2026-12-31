#!/usr/bin/env python3
"""The NFL Matchup page's "<OPP> Team Defense" table: docs/nflvs/{TEAM}.json, one per team — every game it has played
this season and, in each, the other team's quarterbacks, backs, receivers and tight ends who touched the ball, with
their stats and their closing main line per market.

The line is the last one before kickoff that nfl_lines stored (nfl_research's closing boards: FanDuel's when it posted
one, else DraftKings'). What the store lacks (it starts in week 8 of 2026) comes from ESPN, which keeps DraftKings' lines
for past games. Against the store's own DraftKings closes in 44 games of weeks 9, 12 and 15 (2026-12-25), ESPN's was the
same for 97% of receptions, 91% of carries, 61% of receiving yards and 22% of passing yards; 9 in 10 were within 2
receiving yards and 5 passing yards. A past line never changes, so each game's are looked up once (nfl_vs_close.json).

File: {team, rows: [[date, gid, offense, pid, name, group, {market: value}, {market: line}]]}, newest game first.
nfl_research.write calls write() in every build; pickz_beta_deploy.sh runs this file until the live build has it:
    python3 nfl_vs.py --out /home/ubuntu/tennis-odds-collector/docs
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.error
from collections import defaultdict
from pathlib import Path

import nba_research as NR
import nfl_common as C

HERE = Path(__file__).resolve().parent
CACHE = HERE / "nfl_vs_close.json"
PROPS = ("https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/events/{e}/competitions/{e}/odds/100/propBets"
         "?limit=1000")                      # provider 100: DraftKings; over 1000 a page ESPN falls back to 25
FETCH_MAX = 8                                # games asked of ESPN in one page build (a build runs every 2 minutes)
ESPN_MARKETS = {"Total Passing Yards": "pass_yds", "Total Passing Touchdowns": "pass_tds", "Total Passing Attempts": "pass_att",
                "Total Pass Completions": "pass_comp", "Total Passing Interceptions": "pass_int",
                "Longest Passing Completion": "long_comp", "Total Rushing Yards": "rush_yds", "Total Carries": "rush_att",
                "Longest Rush": "long_rush", "Total Receptions": "rec", "Total Receiving Yards": "rec_yds",
                "Longest Reception": "long_rec", "Total Rushing Plus Receiving Yards": "rush_rec_yds",
                "Total Passing Plus Rushing Yards": "pass_rush_yds", "Anytime Touchdown Scorer": "anytime_td"}


def board_lines(board, one_sided):
    """{"pid|market": line} from one game's closing board (nba_research.closing_boards' cache): FanDuel's, else
    DraftKings'."""
    out = {}
    for k, rungs in sorted(((board or {}).get("boards") or {}).items(), key=lambda e: e[0].endswith("|fd")):
        pid, market, _ = k.split("|")
        line = NR.main_line(rungs, market in one_sided)
        if line is None and market in one_sided and any(r[0] == 0.5 and r[1] for r in rungs):
            line = 0.5
        if line is not None:
            out[f"{pid}|{market}"] = line                      # FanDuel's sorts last, so it stands
    return out


def espn_lines(event, by_espn, get):
    """The same from ESPN's record of DraftKings' props for one game; {} when it has none, None when it didn't answer."""
    try:
        items = json.loads(get(PROPS.format(e=event))).get("items") or []
    except urllib.error.HTTPError as e:
        return {} if e.code == 404 else None
    except Exception:
        return None
    out = {}
    for i in sorted(items, key=lambda i: i.get("lastUpdated") or ""):
        market = ESPN_MARKETS.get(((i.get("type") or {}).get("name") or "").replace(" (incl. overtime)", ""))
        pid = by_espn.get(((i.get("athlete") or {}).get("$ref") or "").split("?")[0].rsplit("/", 1)[-1])
        if not market or pid is None:
            continue
        line = 0.5 if market == "anytime_td" else ((i.get("current") or {}).get("target") or {}).get("value")
        if line is not None:
            out[f"{pid}|{market}"] = line
    return out


def lines_of(gids, events, by_espn, boards, one_sided, cache=CACHE, get=None, fetch_max=FETCH_MAX):
    """{gid: {"pid|market": line}} for finished games. boards: the closing boards' file. A game ESPN didn't answer for
    shows what the store has and is asked again next time; after one such miss the rest wait too."""
    get = get or (lambda u: C.fetch(u, timeout=15))
    try:
        cached = json.loads(Path(cache).read_text())
    except (OSError, ValueError):
        cached = {}
    out, todo = {g: cached[g] for g in gids if g in cached}, [g for g in gids if g not in cached]
    if not todo:
        return out
    try:
        stored = json.loads(Path(boards).read_text())
    except (OSError, ValueError):
        stored = {}
    left, new = fetch_max, False
    for gid in todo:
        out[gid] = board_lines(stored.get(gid), one_sided)
        if left <= 0 or not events.get(gid):
            continue
        more = espn_lines(events[gid], by_espn, get)
        left = 0 if more is None else left - 1
        if more is not None:
            out[gid] = cached[gid] = {**more, **out[gid]}
            new = True
    if new:
        tmp = Path(cache).with_name("." + Path(cache).name + ".tmp")
        tmp.write_text(json.dumps(cached, separators=(",", ":")))
        os.replace(tmp, cache)
    return out


def write(out_dir, rows, lines):
    """docs/nflvs/{TEAM}.json from nfl_research.vs_rows' rows, a file only when its content changed. -> files written."""
    d = Path(out_dir) / "nflvs"
    d.mkdir(parents=True, exist_ok=True)
    by = defaultdict(lambda: defaultdict(dict))
    for gid, e in lines.items():
        for k, line in e.items():
            pid, market = k.split("|")
            by[gid][int(pid)][market] = line
    n = 0
    for team, rs in rows.items():
        body = json.dumps({"team": team, "rows": [r + [{m: v for m, v in by[r[1]][r[3]].items() if m in r[6]}] for r in rs]},
                          separators=(",", ":"))
        f = d / f"{team}.json"
        if f.exists() and f.read_text() == body:
            continue
        tmp = d / f".{team}.json.tmp"
        tmp.write_text(body)
        os.replace(tmp, f)
        n += 1
    return n


def build(out_dir, logs, pos, names, players, sched, season, boards, cache=CACHE, get=None, fetch_max=FETCH_MAX):
    """Every team's file for the season. Returns the number written."""
    import nfl_research as R
    rows = R.vs_rows(logs, pos, sorted(C.TEAMS), names, games=None, season=season)
    gids = sorted({r[1] for v in rows.values() for r in v}, reverse=True)
    lines = lines_of(gids, {g["gid"]: g.get("espn") for g in sched}, {str(p["espn"]): pid for pid, p in players.items() if p.get("espn")},
                     boards, R.ONE_SIDED, cache, get, fetch_max)
    return write(out_dir, rows, lines)


def main():
    import datetime as dt

    import nfl_research as R
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="the page's folder (docs)")
    a = ap.parse_args()
    scon, sched = NR._ro(R.STATS), C.schedule(None)
    season, _ = C.current_week(sched, dt.datetime.now(dt.timezone.utc))
    logs, lpos = R.load_logs(scon, (season,))
    players = R.players_of(scon)
    pos = {pid: (players.get(pid) or {}).get("pos") or lpos.get(pid) for pid in set(players) | set(lpos)}
    n = build(a.out, logs, pos, R.names_of(scon), players, sched, season, R.CLOSE_BOARDS, fetch_max=400)
    print(f"nfl_vs: {n} team files -> {a.out}/nflvs")


if __name__ == "__main__":
    main()
