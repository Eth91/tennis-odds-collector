#!/usr/bin/env python3
"""Opener study: can the OPENING line be beaten, and can we tell at open which lines will rise?

The research scorecard grades at the last price before tip, after the books have moved. This replays every finished
game this season at each prop's opening board instead (the first two-sided main rung our scraper saw), and asks:

  1. how far lines move from open to tip (same book, main line);
  2. what blind overs / unders at the opener returned (win rate against the opener's no-vig chance; ROI at its price);
  3. the hindsight prize: overs at the opener on the props whose line later rose (the upper bound of predicting moves);
  4. whether things KNOWN AT OPEN predict a rise and an over: the player's recent averages and minutes against the
     opening line, a new starter, a rotation teammate who missed the last game or is listed Out at open;
  5. the WOWY case (the owner's read): a rotation teammate known out at open, so this player's usage and per-36 with
     that teammate OFF the court (nba_onoff lineups, games before the open only) and his minutes in the games that
     teammate missed give an expected stat; is the opener below it, and do those overs win at the opener?

No peeking: box scores count only for games finished before the open (a game on date D is final by D+1 07:00 UTC);
the injury report is its latest snapshot published before the open. One game at a time, so each read of the change
log is short (no long lock on the collector). Each rule is shown on the season's first and second half (a rule that
works in one half only is noise). Many rules are tried: a lone z of 2 is not proof.

Read-only. Writes opener_study.json (records + summary) and prints the summary.
    nice python3 nba_opener_study.py --out /home/ubuntu/nba-logs
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from collections import defaultdict
from pathlib import Path

import nba_research as R
import nba_research_score as NS

MARKETS = ["points", "rebounds", "assists", "threes", "pra", "pts_reb", "pts_ast", "reb_ast"]
ROT_MIN = 20                    # a rotation teammate: 20+ minutes a game this season, 5+ games
FINAL_H = 7                     # a game on date D is final by D+1 07:00 UTC


def _read(q, sql, args, tries=40):
    """A read that waits out the collectors' write locks (rollback journal: a commit shuts readers out)."""
    import sqlite3, time
    for i in range(tries):
        try:
            return q.execute(sql, args).fetchall()
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) or i == tries - 1:
                raise
            time.sleep(3 + i)


def boards(q, gid):
    """{(pid, stat, book): {"open": (line, o, u), "open_t", "close": (line, o, u)}} for one game, before its tip."""
    tip = _read(q, "SELECT MIN(tip_utc) FROM quotes WHERE gid=?", (gid,))[0][0]
    if not tip:
        return {}, None
    tip = tip[:19]
    rows = sorted(_read(q, "SELECT seen_at, book, gid, pid, stat, line, side, odds FROM quotes WHERE gid=? "
                        "AND pid IS NOT NULL", (gid,)), key=lambda r: r[0])
    out = {}
    for t, changed in R.replay(r for r in rows if r[4] in MARKETS):
        if t >= tip:
            break
        for (g, pid, stat, book), st_ in changed.items():
            m = R.main_of(st_)
            if m is None or not m[1] or not m[2]:
                continue
            rec = out.setdefault((pid, stat, book), {"open": m, "open_t": t, "close": m})
            rec["close"] = m
    return out, tip


def known_by(open_t):
    """The last game date whose box score was final at open_t."""
    t = dt.datetime.fromisoformat(open_t[:19]) - dt.timedelta(hours=FINAL_H)
    return (t.date() - dt.timedelta(days=1)).isoformat()


class Reports:
    """The official report as of any time: each game date's snapshots read once."""
    def __init__(self, ncon):
        self.n, self.c = ncon, {}

    def at(self, date, t):
        """{team: [pid]} Out / Doubtful in the latest snapshot published before t (ISO UTC); None: none yet."""
        if self.n is None:
            return None
        if date not in self.c:
            marks = defaultdict(lambda: [None, defaultdict(list)])
            for mark, pub, team, pid, st in self.n.execute(
                    "SELECT mark, published_at, team, pid, status FROM snapshots WHERE game_date=?", (date,)):
                e = marks[mark]; e[0] = pub
                if pid is not None and st in ("Out", "Doubtful"):
                    e[1][team].append(int(pid))
            self.c[date] = sorted(marks.values(), key=lambda e: e[0] or "")
        best = None
        for pub, teams in self.c[date]:
            if pub and pub < t:
                best = teams
        return best


USE = lambda st: (st[4] or 0) + .44 * (st[6] or 0) + (st[7] or 0)          # pstats fga, fta, tov -> used
PART = {"pts": 0, "reb": 1, "ast": 2, "fg3m": 3}


def onoff(season):
    """{team: [(date, [(five set, secs, {pid: stats})])]} from nba_onoff.sqlite, oldest first."""
    import sqlite3
    path = R.HERE / "nba_onoff.sqlite"
    if not path.exists():
        return {}
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    dates = {g: d for g, d in c.execute("SELECT gid, date FROM games WHERE season=?", (season,))}
    segs = {}
    for g, team, lu, secs in c.execute("SELECT gid, team, lineup, secs FROM lineups"):
        if g in dates:
            segs[(g, team, lu)] = [set(int(x) for x in lu.split(",")), secs or 0, {}]
    for row in c.execute("SELECT gid, team, lineup, pid, pts, reb, ast, fg3m, fga, fg3a, fta, tov FROM pstats"):
        e = segs.get(row[:3])
        if e:
            e[2][row[3]] = row[4:]
    c.close()
    by = defaultdict(lambda: defaultdict(list))
    for (g, team, _), e in segs.items():
        by[team][(dates[g], g)].append(e)
    return {t: sorted(((d, v) for (d, g), v in gs.items()), key=lambda x: x[0]) for t, gs in by.items()}


def wowy(lineups, pid, outs, parts, kb, date):
    """His per-36 of the stat and usage share with every one of `outs` off the court vs any on, his time only, from
    games final before the open: {secs_off, secs_on, r36_off, r36_on, usg_off, usg_on} (None with no time)."""
    acc = {"off": [0, 0.0, 0.0, 0.0], "on": [0, 0.0, 0.0, 0.0]}          # secs, stat, his used, five's used
    for d, segs in lineups:
        if d > kb or d >= date:
            break
        for five, secs, st in segs:
            if pid not in five:
                continue
            a = acc["off" if not (five & outs) else "on"]
            me = st.get(pid)
            a[0] += secs
            if me:
                a[1] += sum(me[PART[k]] or 0 for k in parts); a[2] += USE(me)
            a[3] += sum(USE(x) for x in st.values())
    f = lambda a, i: (a[i] / a[0] * 2160) if a[0] else None
    u = lambda a: (100 * a[2] / a[3]) if a[3] else None
    return {"secs_off": acc["off"][0], "secs_on": acc["on"][0], "r36_off": f(acc["off"], 1), "r36_on": f(acc["on"], 1),
            "usg_off": u(acc["off"]), "usg_on": u(acc["on"])}


def study(lines=None, matchup=None, news=None, season=None, only=None):
    import nba_matchup as MU
    q, ncon = R._ro(lines or R.LINES), R._ro(news or R.NEWS)
    m = MU.connect(Path(matchup or MU.DB))
    season = season or R.season_of(dt.date.today().isoformat())
    games = {g: (d, h, a) for g, d, h, a in m.execute(
        "SELECT gid, date, home, away FROM games WHERE season=? AND home_pts IS NOT NULL ORDER BY date", (season,))}
    if only:                                                  # one night's games (--date): the box data still covers the season
        games = {g: v for g, v in games.items() if v[0] == only}
    box = {(g, p): {"pts": a, "reb": b, "ast": c, "fg3m": d, "team": t} for g, p, a, b, c, d, t in m.execute(
        "SELECT p.gid, p.pid, p.pts, p.reb, p.ast, p.fg3m, p.team FROM player_games p JOIN games g ON g.gid=p.gid "
        "WHERE g.season=? AND g.home_pts IS NOT NULL", (season,))}
    team_games = defaultdict(list)                            # team -> [(date, gid, {pid: min})]
    for g, d, team, pid, mn in m.execute(
            "SELECT p.gid, g.date, p.team, p.pid, p.min FROM player_games p JOIN games g ON g.gid=p.gid "
            "WHERE g.season=? AND g.home_pts IS NOT NULL ORDER BY g.date", (season,)):
        tg = team_games[team]
        if not tg or tg[-1][1] != g:
            tg.append((d, g, {}))
        tg[-1][2][pid] = mn or 0
    recs, logs_cache = [], {}
    reports, LU = Reports(ncon), onoff(season)
    for n, (gid, (date, home, away)) in enumerate(games.items()):
        bd, tip = boards(q, gid)
        if not bd:
            continue
        by = defaultdict(dict)
        for (pid, stat, book), r in bd.items():
            by[(pid, stat)][book] = r
        pids = {k[0] for k in by} - set(logs_cache)
        if pids:
            logs_cache.update(R.game_logs(m, pids, (season,)))
        rep_tip = reports.at(date, tip + "+00:00") or {}
        for (pid, stat), bks in by.items():
            b = box.get((gid, pid))
            if not b:
                continue                                      # did not play: void
            bk = "fd" if "fd" in bks else "dk"
            r = bks[bk]
            line, o, u = r["open"]
            val = R.stat_value(b, stat)
            if val is None:
                continue
            team = b["team"]
            kb = known_by(r["open_t"])
            prior = [dict(zip(R.LOG_COLS, x)) for x in logs_cache.get(pid, []) if x[0] <= kb and x[0] < date]
            vals = [v for v in (R.stat_value(l, stat) for l in prior) if v is not None]
            if len(vals) < 5:
                continue
            mins = [l["min"] or 0 for l in prior]
            avg = lambda xs: sum(xs) / len(xs) if xs else None
            # teammates: rotation players (this season, before the open) who missed his team's last final game, and
            # those Out / Doubtful in the report published before the open (and before tip: news after the open)
            tg = [x for x in team_games[team] if x[0] <= kb and x[0] < date]
            seen = defaultdict(list)
            for _, _, mm in tg:
                for p_, mn in mm.items():
                    seen[p_].append(mn)
            rot = {p_ for p_, xs in seen.items() if p_ != pid and len(xs) >= 5 and avg(xs) >= ROT_MIN}
            missed_last = bool(tg) and any(p_ not in tg[-1][2] for p_ in rot)
            rep_open = reports.at(date, r["open_t"][:19] + "+00:00")
            out_open = [x for x in (rep_open or {}).get(team, []) if x in rot]
            out_tip = [x for x in rep_tip.get(team, []) if x in rot]
            # known out at open: the report then; before tonight's first report, who missed the last game
            missed = {p_ for p_ in rot if tg and p_ not in tg[-1][2]}
            outs = set(out_open) if rep_open is not None else missed
            w = {}
            if outs and stat in R.MARKETS and all(k in PART for k in R.MARKETS[stat][1]):
                w = wowy(LU.get(team, []), pid, outs, R.MARKETS[stat][1], kb, date)
                gw = [mm.get(pid) for _, _, mm in tg if pid in mm and not (outs & set(mm))]   # games they all missed
                w["mpg_wo"] = round(avg(gw), 1) if len(gw) >= 2 else None
                w["gp_wo"] = len(gw)
                mpg = w["mpg_wo"] if w["mpg_wo"] is not None else avg(mins)
                w["exp"] = round(w["r36_off"] * mpg / 36, 2) if w["r36_off"] is not None and w["secs_off"] >= 1200 else None
                w = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in w.items()}
            closes = {k: v["close"][0] for k, v in bks.items()}
            fair = R.no_vig(o, u)
            recs.append({
                "gid": gid, "date": date, "pid": pid, "stat": stat, "book": bk, "open_t": r["open_t"], "tip": tip,
                "h_before": round((dt.datetime.fromisoformat(tip) - dt.datetime.fromisoformat(r["open_t"][:19]))
                                  .total_seconds() / 3600, 1),
                "line": line, "o": o, "u": u, "fair": round(fair, 4), "close": r["close"][0],
                "close_o": r["close"][1], "close_u": r["close"][2], "closes": closes, "val": val,
                "avg5": round(avg(vals[-5:]), 2), "avg10": round(avg(vals[-10:]), 2), "avg_szn": round(avg(vals), 2),
                "hit10": sum(1 for v in vals[-10:] if v > line), "n10": len(vals[-10:]),
                "min3": round(avg(mins[-3:]), 1), "min_szn": round(avg(mins), 1), "min_last": mins[-1],
                "start_last": bool(prior[-1]["starter"]), "start_rate": round(avg([1 if l["starter"] else 0 for l in prior]), 2),
                "mate_missed_last": missed_last, "mate_out_open": bool(out_open),
                "news_after_open": bool(set(out_tip) - set(out_open)),
                "outs": sorted(outs), "outs_from": "report" if rep_open is not None else "missed_last", "w": w,
            })
        if n % 50 == 0:
            print(f"  {n}/{len(games)} games, {len(recs)} props", flush=True)
    for c in (q, ncon, m):
        if c is not None:
            c.close()
    return recs


# ── the summary ──────────────────────────────────────────────────────────────────────────────────────────────

def bet(recs, side):
    """{n, won, implied, z, roi} betting `side` at each record's opener (pushes void)."""
    rs = [r for r in recs if r["val"] != r["line"]]
    if not rs:
        return {"n": 0}
    won = [(r["val"] > r["line"]) == (side == "over") for r in rs]
    p = [r["fair"] if side == "over" else 1 - r["fair"] for r in rs]
    pay = [(r["o"] if side == "over" else r["u"]) for r in rs]
    n, w, e = len(rs), sum(won), sum(p)
    var = sum(x * (1 - x) for x in p)
    return {"n": n, "won": round(w / n, 3), "implied": round(e / n, 3), "z": round((w - e) / math.sqrt(var), 2) if var else None,
            "roi": round(sum((pay[i] - 1) if won[i] else -1 for i in range(n)) / n * 100, 1)}


def move_of(r):
    return r["close"] - r["line"]


def wb(r, k):
    """His WOWY boost (off minus on) in usage % or per-36, with 20+ minutes each side; -99 without."""
    w = r.get("w") or {}
    a, b = w.get(k + "_off"), w.get(k + "_on")
    return a - b if a is not None and b is not None and w.get("secs_off", 0) >= 1200 and w.get("secs_on", 0) >= 1200 else -99


RULES = {
    # known at open
    "avg10 ≥ line + 1.5": lambda r: r["avg10"] >= r["line"] + 1.5,
    "avg10 ≥ line + 3": lambda r: r["avg10"] >= r["line"] + 3,
    "avg5 ≥ line + 2": lambda r: r["avg5"] >= r["line"] + 2,
    "season avg ≥ line + 2": lambda r: r["avg_szn"] >= r["line"] + 2,
    "hit 7+ of last 10 at the opener": lambda r: r["n10"] == 10 and r["hit10"] >= 7,
    "minutes last 3 ≥ season + 4": lambda r: r["min3"] >= r["min_szn"] + 4,
    "minutes last game ≥ season + 6": lambda r: r["min_last"] >= r["min_szn"] + 6,
    "new starter (started last, usually not)": lambda r: r["start_last"] and r["start_rate"] < .5,
    "rotation teammate missed last game": lambda r: r["mate_missed_last"],
    "rotation teammate Out at open": lambda r: r["mate_out_open"],
    "opened 12+ h before tip": lambda r: r["h_before"] >= 12,
    # the WOWY case: a rotation teammate known out at open
    "teammate out at open (any)": lambda r: bool(r["outs"]),
    "out + usage up 3+ without him": lambda r: wb(r, "usg") >= 3,
    "out + usage up 5+ without him": lambda r: wb(r, "usg") >= 5,
    "out + per-36 up 3+ without him": lambda r: wb(r, "r36") >= 3,
    "out + minutes without him ≥ season + 4": lambda r: (r["w"].get("mpg_wo") or 0) >= r["min_szn"] + 4,
    "out + WOWY expected ≥ line + 1.5": lambda r: r["w"].get("exp") is not None and r["w"]["exp"] >= r["line"] + 1.5,
    "out + WOWY expected ≥ line + 3": lambda r: r["w"].get("exp") is not None and r["w"]["exp"] >= r["line"] + 3,
    "out + usage up 3+ + expected ≥ line + 1.5": lambda r: wb(r, "usg") >= 3 and r["w"].get("exp") is not None
                                                  and r["w"]["exp"] >= r["line"] + 1.5,
    "out (from the report) + usage up 3+": lambda r: r["outs_from"] == "report" and wb(r, "usg") >= 3,
    "opened < 6 h before tip": lambda r: r["h_before"] < 6,
}
HINDSIGHT = {
    "line rose 1+ by tip": lambda r: move_of(r) >= 1,
    "line rose 2+ by tip": lambda r: move_of(r) >= 2,
    "line flat": lambda r: move_of(r) == 0,
    "line fell 1+ by tip": lambda r: move_of(r) <= -1,
    "teammate news after the open": lambda r: r["news_after_open"],
}


def summary(recs):
    recs = [r for r in recs if r["stat"] in MARKETS]
    dates = sorted({r["date"] for r in recs})
    mid = dates[len(dates) // 2] if dates else ""
    mv = [move_of(r) for r in recs]
    dist = {k: round(sum(1 for x in mv if f(x)) / len(mv), 3) for k, f in
            (("rose 0.5+", lambda x: x >= .5), ("rose 1+", lambda x: x >= 1), ("rose 2+", lambda x: x >= 2),
             ("flat", lambda x: x == 0), ("fell 0.5+", lambda x: x <= -.5), ("fell 1+", lambda x: x <= -1))} if mv else {}
    base_rise = sum(1 for x in mv if x >= 1) / len(mv) if mv else 0

    def row(f):
        sel = [r for r in recs if f(r)]
        a, b = [r for r in sel if r["date"] < mid], [r for r in sel if r["date"] >= mid]
        rise = sum(1 for r in sel if move_of(r) >= 1) / len(sel) if sel else None
        return {"overs": bet(sel, "over"), "first_half": bet(a, "over"), "second_half": bet(b, "over"),
                "rose_1plus": round(rise, 3) if rise is not None else None}
    by_stat = {s: {"n": sum(1 for r in recs if r["stat"] == s), "overs": bet([r for r in recs if r["stat"] == s], "over"),
                   "unders": bet([r for r in recs if r["stat"] == s], "under"),
                   "rose_1plus": round(sum(1 for r in recs if r["stat"] == s and move_of(r) >= 1) /
                                       max(1, sum(1 for r in recs if r["stat"] == s)), 3)} for s in MARKETS}
    return {"props": len(recs), "game_days": len(dates), "from": dates[0] if dates else None, "to": dates[-1] if dates else None,
            "split_at": mid, "move": dist, "base_rose_1plus": round(base_rise, 3),
            "blind": {"overs": bet(recs, "over"), "unders": bet(recs, "under")}, "by_stat": by_stat,
            "hindsight": {k: row(f) for k, f in HINDSIGHT.items()}, "rules": {k: row(f) for k, f in RULES.items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--from-json", help="re-summarise saved records")
    ap.add_argument("--date", help="only this night's games (writes opener_study_<date>.json)")
    a = ap.parse_args()
    out = Path(a.out) / (f"opener_study_{a.date}.json" if a.date else "opener_study.json")
    recs = json.loads(Path(a.from_json).read_text())["records"] if a.from_json else study(only=a.date)
    s = summary(recs)
    out.write_text(json.dumps({"summary": s, "records": recs}))
    print(json.dumps(s, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
