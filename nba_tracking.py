#!/usr/bin/env python3
"""NBA player-tracking stats per game — rebound chances, potential assists, touches.

For NBA_TRACKING_PREREG.md. The league's tracking box score (boxscoreplayertrackv3) carries
rebound chances but NOT potential assists; the season endpoint `leaguedashptstats` carries both,
and filtered to ONE date (DateFrom = DateTo) it returns every player's single game (GP = 1,
verified 2026-10-23: Trae Young 2024-01-15, 23 potential assists / 13 assists). So: one call per
game date per measure — ~170 dates a season, not ~1,230 games.

Stores nba_tracking.sqlite (gitignored):
  tracking  (date, player_id) -> potential_ast, ast_trk, passes, secondary_ast, ft_ast,
            reb_chances, oreb_chances, dreb_chances, reb_trk
  fetched   (date, measure) -> rows, fetched_at        — resumable: done dates are skipped
  posted    (date, player_id) -> potential_ast, reb_chances of a date still pending because a team that played has no
            rows yet (2026-12-23: DEN-LAL missing, the other 14 games posted). Only the Pickz page reads it
            (nba_research.tracking); the rules read tracking and fetched, where a missing row counts as 0.

`--verify` is the prereg's INTEGRITY GATE: the tracking feed's own AST/REB must equal the box
score's (nba_gamelogs.sqlite logs_full) on >= 99% of joined player-games, and every box player-game
with minutes should have a tracking row. Exit 1 if not.

    python nba_tracking.py --fetch --seasons 2022-23 2023-24 2024-25
    python nba_tracking.py --fetch --seasons 2025-26 --current    # + this season's played dates
    python nba_tracking.py --fetch --dates 2026-04-01 2026-10-22     # pending dates only (amendment 33)
    python nba_tracking.py --verify

WHERE. stats.nba.com answers the Oracle VM with curl_cffi impersonation (verified 2026-10-23), so the
NBA engine's copy on the VM keeps its own nba_tracking.sqlite: 2025-26 backfilled, the current season
fetched daily (`--current`: game dates from nba_season_boxes.json, before today ET). That feeds the
OPPORTUNITY-CONFIRMED tracked cell (NBA_SPEED_PREREG.md amendment 9).
"""
from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
import time
from pathlib import Path

from curl_cffi import requests as cr

HERE = Path(__file__).resolve().parent
DB = HERE / "nba_tracking.sqlite"
LOGS = HERE / "nba_gamelogs.sqlite"
BOXES = HERE / "nba_season_boxes.json"                      # nba_rosters' box-score cache: who played each date
H = {"Referer": "https://www.nba.com/", "Origin": "https://www.nba.com", "Accept": "application/json",
     "x-nba-stats-origin": "stats", "x-nba-stats-token": "true"}
URL = ("https://stats.nba.com/stats/leaguedashptstats?Season={season}&SeasonType=Regular%20Season"
       "&LeagueID=00&PerMode=Totals&PlayerOrTeam=Player&PtMeasureType={measure}&LastNGames=0&Month=0"
       "&OpponentTeamID=0&TeamID=0&DateFrom={d}&DateTo={d}&GameScope=&PlayerExperience="
       "&PlayerPosition=&StarterBench=&Outcome=&Location=&SeasonSegment=&VsConference=&VsDivision="
       "&College=&Conference=&Country=&Division=&DraftPick=&DraftYear=&Height=&Weight=")
COLS = {"Passing": {"POTENTIAL_AST": "potential_ast", "AST": "ast_trk", "PASSES_MADE": "passes",
                    "SECONDARY_AST": "secondary_ast", "FT_AST": "ft_ast"},
        "Rebounding": {"REB_CHANCES": "reb_chances", "OREB_CHANCES": "oreb_chances",
                       "DREB_CHANCES": "dreb_chances", "REB": "reb_trk"}}
DDL = """
CREATE TABLE IF NOT EXISTS tracking (
    date TEXT, player_id INTEGER, potential_ast REAL, ast_trk REAL, passes REAL,
    secondary_ast REAL, ft_ast REAL, reb_chances REAL, oreb_chances REAL, dreb_chances REAL,
    reb_trk REAL, PRIMARY KEY (date, player_id));
CREATE TABLE IF NOT EXISTS fetched (date TEXT, measure TEXT, rows INTEGER, fetched_at TEXT,
    PRIMARY KEY (date, measure));
CREATE TABLE IF NOT EXISTS posted (
    date TEXT, player_id INTEGER, potential_ast REAL, reb_chances REAL, PRIMARY KEY (date, player_id));
"""
PAUSE_S = 1.0
# AMENDMENT 33: GP = 1 did not stop 2026-04-01 (multi-game totals: 517 potential assists in 18 min) or
# 2026-10-22 (Jokić 44 potential assists / 101 passes in 35 min). A row past these caps is not one game.
# Per minute = the props page's caps (nba_research.game_logs), on the response's MIN floored at 10:
# without the floor, 1 minute and 2 rebound chances rejected 26 good dates of the 2025-26 store.
CAP_PER_MIN = {"POTENTIAL_AST": 1.0, "REB_CHANCES": 1.4}
MIN_FLOOR = 10.0
CAP_ABS = {"POTENTIAL_AST": 40, "PASSES_MADE": 150}          # only if a response has no MIN column


def implausible(rs):
    """Why this response cannot be one game per player (a string), or None if it can."""
    ix = {h: k for k, h in enumerate(rs["headers"])}
    who = ix.get("PLAYER_NAME", ix["PLAYER_ID"])
    for r in rs["rowSet"]:
        if "MIN" in ix:
            m = max(r[ix["MIN"]] or 0.0, MIN_FLOOR)
            for c, cap in CAP_PER_MIN.items():
                if c in ix and (r[ix[c]] or 0) / m > cap:
                    return f"{r[who]}: {c} {r[ix[c]]} in {r[ix['MIN']]} min (cap {cap}/min)"
        else:
            for c, cap in CAP_ABS.items():
                if c in ix and (r[ix[c]] or 0) > cap:
                    return f"{r[who]}: {c} {r[ix[c]]} (cap {cap}, no MIN column)"
    return None


def _get(url, tries=4):
    for k in range(tries):
        try:
            r = cr.get(url, impersonate="chrome", timeout=60, headers=H)
            if r.status_code == 200:
                return r.json()["resultSets"][0]
            err = f"HTTP {r.status_code}"
        except Exception as e:                       # timeouts, resets
            err = type(e).__name__
        time.sleep(5 * (k + 1))                      # back off: 5, 10, 15 s
    raise RuntimeError(f"gave up after {tries} tries ({err})")


def game_dates(seasons):
    con = sqlite3.connect(f"file:{LOGS}?mode=ro", uri=True)
    q = f"SELECT DISTINCT date, season FROM logs_full WHERE season IN ({','.join('?' * len(seasons))})"
    out = sorted(con.execute(q, seasons).fetchall())
    con.close()
    return out


def season_of(d):
    """'2026-10-23' -> '2026-27' (the NBA season a date belongs to)."""
    y = int(d[:4])
    return f"{y}-{(y + 1) % 100:02d}" if int(d[5:7]) >= 8 else f"{y - 1}-{y % 100:02d}"


def current_dates(today_et=None):
    """This season's played dates from nba_rosters' box-score cache, strictly before today (ET)."""
    import json
    from zoneinfo import ZoneInfo
    today_et = today_et or dt.datetime.now(dt.timezone.utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()
    if not BOXES.exists():
        return []
    dates = {g["date"] for g in json.loads(BOXES.read_text()).values() if g.get("date")}
    return sorted((d, season_of(d)) for d in dates if d < today_et)


def played(path=None):
    """{date: {team: {pid}}} of who played, from the box-score cache ({} without it)."""
    import json
    path = path or BOXES
    out = {}
    if path.exists():
        for g in json.loads(path.read_text()).values():
            for p in g.get("players") or ():
                out.setdefault(g.get("date"), {}).setdefault(p["team"], set()).add(int(p["pid"]))
    return out


def missing_teams(rs, teams):
    """AMENDMENT 34: the teams that played that date with no player in this response, i.e. a date posted part way."""
    ix = {h: k for k, h in enumerate(rs["headers"])}
    ids = {int(r[ix["PLAYER_ID"]]) for r in rs["rowSet"]}
    return sorted(t for t, pids in teams.items() if not pids & ids)


def post_part(con, d, got, missing, teams):
    """A pending date's posted games, for the page (table posted): the players of the teams with rows in both measures."""
    if set(got) != set(COLS) or not all(rs["rowSet"] for rs in got.values()):
        return
    val = {}
    for measure, c in (("Passing", "POTENTIAL_AST"), ("Rebounding", "REB_CHANCES")):
        rs = got[measure]
        ix = {h: k for k, h in enumerate(rs["headers"])}
        val[measure] = {int(r[ix["PLAYER_ID"]]): r[ix[c]] for r in rs["rowSet"]}
    ok = {p for t, pids in teams.items() if t not in missing for p in pids}
    con.execute("DELETE FROM posted WHERE date=?", (d,))
    con.executemany("INSERT INTO posted VALUES (?, ?, ?, ?)",
                    [(d, p, v, val["Rebounding"].get(p)) for p, v in val["Passing"].items() if p in ok])
    con.commit()


def fetch(seasons, current=False, dates=()):
    """Fetch every pending (date, measure). Returns the dates REJECTED by `implausible`: nothing of
    theirs is stored, for either measure (opp_cell would read a missing measure as 0), and they stay
    pending, so the next run retries them."""
    con = sqlite3.connect(DB)
    con.executescript(DDL)
    want = ((game_dates(seasons) if seasons else []) + (current_dates() if current else [])
            + [(d, season_of(d)) for d in dates])
    todo = [((d, s), [m for m in COLS
                      if not con.execute("SELECT 1 FROM fetched WHERE date=? AND measure=?", (d, m)).fetchone()])
            for d, s in sorted(set(want))]
    todo = [(ds, ms) for ds, ms in todo if ms]
    n = sum(len(ms) for _, ms in todo)
    print(f"{n} (date, measure) calls to make", flush=True)
    t0, i, rejected, who = time.time(), 0, [], played()
    for (d, season), measures in todo:
        got = {}
        for measure in measures:
            mmddyyyy = f"{d[5:7]}/{d[8:10]}/{d[:4]}"
            rs = _get(URL.format(season=season, measure=measure, d=mmddyyyy))
            ix = {h: k for k, h in enumerate(rs["headers"])}
            gp_bad = [r for r in rs["rowSet"] if r[ix["GP"]] not in (0, 1)]
            if gp_bad:                               # one date must mean one game per player
                raise RuntimeError(f"{d} {measure}: {len(gp_bad)} rows with GP > 1 — the date filter failed")
            got[measure] = rs
            i += 1
            time.sleep(PAUSE_S)
        bad = [(m, w) for m, rs in got.items() if (w := implausible(rs))]
        if bad:
            print(f"  REJECTED {d} {bad[0][0]}: {bad[0][1]} · nothing stored, stays pending", flush=True)
            rejected.append(d)
            continue
        short = {m: miss for m, rs in got.items() if rs["rowSet"] and (miss := missing_teams(rs, who.get(d, {})))}
        if short:                                    # posted part way: storing it would mark the date done for good
            m, miss = next(iter(short.items()))
            print(f"  INCOMPLETE {d} {m}: no rows yet for {', '.join(miss)} · nothing stored, stays pending", flush=True)
            post_part(con, d, got, {t for miss in short.values() for t in miss}, who.get(d, {}))
            continue
        con.execute("DELETE FROM posted WHERE date=?", (d,)) if all(rs["rowSet"] for rs in got.values()) else None
        for measure, rs in got.items():
            ix = {h: k for k, h in enumerate(rs["headers"])}
            cols = COLS[measure]
            for r in rs["rowSet"]:
                con.execute("INSERT OR IGNORE INTO tracking (date, player_id) VALUES (?, ?)",
                            (d, int(r[ix["PLAYER_ID"]])))
                con.execute(f"UPDATE tracking SET {', '.join(f'{v}=?' for v in cols.values())} "
                            "WHERE date=? AND player_id=?",
                            (*[r[ix[c]] for c in cols], d, int(r[ix["PLAYER_ID"]])))
            # A game date ALWAYS has rows once published. Zero rows = the league has not posted that
            # night's tracking yet (2026-10-24: the 10-23 games, fetched at 08:00 UTC). Marking it done
            # would skip it forever; leave it pending so the next run retries.
            if rs["rowSet"]:
                con.execute("INSERT OR REPLACE INTO fetched VALUES (?,?,?,?)",
                            (d, measure, len(rs["rowSet"]), dt.datetime.now(dt.timezone.utc).isoformat()))
        con.commit()
        if i // 25 != (i - len(measures)) // 25 or i == n:     # crossed a multiple of 25 calls, or done
            rate = (time.time() - t0) / i
            print(f"  {i}/{n} · {d} " + " · ".join(f"{m} {len(rs['rowSet'])} rows" for m, rs in got.items())
                  + f" · ~{(n - i) * rate / 60:.0f} min left", flush=True)
    con.close()
    return rejected


def verify():
    """The prereg integrity gate. Agreement is measured where BOTH numbers exist (a SQL NULL
    compares as neither equal nor unequal — the first version counted every missing row as a
    disagreement and read 91% for a feed that agreed 100%). The Rebounding feed OMITS players with
    no rebound chances, so a missing rebounding row must be a zero-rebound game nearly always."""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute(f"ATTACH DATABASE 'file:{LOGS}?mode=ro' AS g")
    ok = True
    for (season, n_box, n_row, n_ast, ast_eq, n_reb, reb_eq, n_noreb, noreb_zero) in con.execute("""
        SELECT l.season, COUNT(*), COUNT(t.player_id),
               COUNT(t.ast_trk), SUM(t.ast_trk = l.ast),
               COUNT(t.reb_trk), SUM(t.reb_trk = l.reb),
               SUM(t.player_id IS NOT NULL AND t.reb_trk IS NULL),
               SUM(t.player_id IS NOT NULL AND t.reb_trk IS NULL AND l.reb = 0)
        FROM g.logs_full l LEFT JOIN tracking t ON t.date = l.date AND t.player_id = l.player_id
        WHERE l.min > 0 AND l.date IN (SELECT date FROM fetched GROUP BY date HAVING COUNT(*) = 2)
        GROUP BY l.season"""):
        cov = n_row / n_box
        a = (ast_eq or 0) / max(1, n_ast)
        r = (reb_eq or 0) / max(1, n_reb)
        z = (noreb_zero or 0) / max(1, n_noreb) if n_noreb else 1.0
        good = cov >= 0.97 and a >= 0.99 and r >= 0.99 and z >= 0.90
        ok &= good
        print(f"{season}: box player-games {n_box:,} · tracked {n_row:,} ({100 * cov:.1f}%) · AST agrees "
              f"{100 * a:.2f}% of {n_ast:,} · REB agrees {100 * r:.2f}% of {n_reb:,} · no rebounding row "
              f"{n_noreb or 0} ({100 * z:.0f}% zero-rebound games) -> {'OK' if good else 'FAIL'}")
    d = con.execute("SELECT COUNT(DISTINCT date), SUM(rows) FROM fetched").fetchone()
    print(f"dates fetched: {d[0]} · rows returned: {d[1]:,}")
    return ok

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--seasons", nargs="+", default=None)
    ap.add_argument("--current", action="store_true", help="also this season's played dates (daily on the VM)")
    ap.add_argument("--dates", nargs="+", default=[], help="also these YYYY-MM-DD dates (a pending date only: "
                    "delete its rows and fetched markers first to refetch it)")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    rejected = []
    if a.fetch:
        seasons = a.seasons if a.seasons is not None else ([] if a.current or a.dates else ["2022-23", "2023-24", "2024-25"])
        rejected = fetch(seasons, current=a.current, dates=a.dates)
    if a.verify and not verify():
        sys.exit(1)
    sys.exit(1 if rejected else 0)
