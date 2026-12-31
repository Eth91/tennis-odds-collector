#!/usr/bin/env python3
"""Research scorecard for the Pickz NFL prop page: does anything the page shows predict results beyond the price?
The NFL twin of nba_research_score.py, graded the same way.

Every finished game this season that had prices before kickoff (nfl_lines starts 2026 week 8) is replayed as the
page would have shown it:
  prices    each book's board rebuilt from nfl_lines.quotes (a change log) as of the last change BEFORE kickoff;
            graded at FanDuel's main rung, else DraftKings'. fair = the books' mean no-vig at that rung. Yes-only
            markets (anytime TD, sacks) have no two-sided price and are left out.
  history   the player's games strictly before this one (this season and last, as the page's L5/L10/L20).
  DvP       defense vs position from games before that day (a defense with under 3 games keeps last season's).
  weather   nfl_weather's cache. For a finished game that is the stadium's archived weather, not the forecast the
            page showed before kickoff (forecasts are not kept), so the Windy row is slightly hindsight.
  stale     each flag stale_lines logged (stale_flags_nfl.jsonl), graded at the LAGGING book's old line and price
            as they stood when it fired, the way the leading book moved.
Each signal picks a side, graded on wins against the fair probability of that side and on return at the best
closing price. A signal "helps" only when it beats the price by 2+ standard errors over 100+ picks; props from one
game are not independent, so that bar is loose. Small samples are shown as they are.

Read-only. Writes docs/nfl_research_score.json, which the page shows. Nightly cron on the VM.
    python3 nfl_research_score.py --out /home/ubuntu/tennis-odds-collector/docs
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

import nba_research as NR
import nba_research_score as NS
import nfl_common as C
import nfl_research as F

WIND_MARKETS = ("pass_yds", "pass_comp", "pass_att", "rec_yds", "rec", "long_rec", "long_comp")
STALE_LOG = F.HERE / "stale_flags_nfl.jsonl"


def grade(lines=None, stats=None, sched=None, weather=None, stale=None, today=None):
    """([prop record], [stale record]) for every gradable prop of the current season's finished games."""
    import nfl_weather as NW
    today = today or dt.date.today().isoformat()
    sched = sched if sched is not None else C.schedule(None)
    q, scon = NR._ro(lines or F.LINES), NR._ro(stats or F.STATS)
    if q is None or scon is None:
        return [], []
    season = max(g["season"] for g in sched if g["date"] <= today)
    logs, lpos = F.load_logs(scon, (season - 1, season))
    players = F.players_of(scon)
    pos = {pid: (players.get(pid) or {}).get("pos") or lpos.get(pid) for pid in set(players) | set(lpos)}
    D, G = F.COL["date"], F.COL["gid"]
    box = {(r[G], pid): r for pid, rows in logs.items() for r in rows}
    games = {g["gid"]: g for g in sched if g["season"] == season and g["date"] < today}
    played = {gid for gid, _ in box if gid in games}
    gids = sorted(played)
    boards = NS.boards_before_tip(q, gids, markets=F.MARKETS)
    keys = defaultdict(dict)
    for (gid, pid, stat, book), b in boards.items():
        if stat not in F.ONE_SIDED:
            keys[(gid, pid, stat)][book] = b
    wx = NW.load() if weather is None else weather
    prev_t = F.dvp_tables(logs, pos, season - 1)
    cur = {}
    out = []
    for (gid, pid, stat), bks in sorted(keys.items()):
        g, b = games[gid], box.get((gid, pid))
        if not b:
            continue                                         # did not play: void
        books = {}
        for bk, brd in bks.items():
            if brd["close"]:
                rr = NR.rungs_of(brd["close"])
                books[bk] = {"rungs": rr, "main": NR.main_line(rr), "open": brd["open"]}
        main_bk = books.get("fd") if (books.get("fd") or {}).get("main") is not None else books.get("dk")
        if not main_bk or main_bk["main"] is None:
            continue
        line = main_bk["main"]
        fair, nb = NR.fair_at(books, line)
        val = F.stat_value(dict(zip(F.LOG_COLS, b)), stat)
        if fair is None or val is None or val == line:
            continue                                         # unpriced, or a push: void
        date = g["date"]
        prior = [dict(zip(F.LOG_COLS, r)) for r in logs.get(pid, []) if r[D] < date]
        vals = [v for v in (F.stat_value(l, stat) for l in prior) if v is not None]
        cur_vals = [v for l, v in zip(prior, vals) if NR.season_of(l["date"]) == F.season_str(season)]

        def win(n):
            w = vals[-n:] if n else cur_vals
            return sum(1 for v in w if v > line), len(w)
        team = b[F.COL["team"]]
        opp = b[F.COL["opp"]]
        grp = F.GROUP.get(pos.get(pid))
        tier = None
        if grp and stat in F.DVP_MARKETS.get(grp, ()):
            if date not in cur:
                cur[date] = F.dvp_tables(logs, pos, season, before=date)
            ct = cur[date]
            tbl = ct["dvp"] if (ct["n"].get(opp) or 0) >= F.RANK_MIN else prev_t["dvp"]
            r_ = (tbl.get(grp) or {}).get(stat, {}).get(opp)
            n_ = len(C.TEAMS)
            if r_:
                tier = "soft" if r_ > n_ * 2 / 3 else "tough" if r_ <= n_ / 3 else "mid"
        w = wx.get(gid) or {}
        windy = None if w.get("w") is None else bool(not w.get("in") and w["w"] >= NW.WINDY)
        fd_open = (books.get("fd") or {}).get("open")
        spr = b[F.COL["spr"]]
        out.append({"gid": gid, "date": date, "pid": pid, "stat": stat, "line": line, "over": val > line,
                    "fair": fair, "nbooks": nb, "books": books, "team": team,
                    "l5": win(5), "l10": win(10), "l20": win(20), "szn": win(0), "tier": tier, "windy": windy,
                    "fav": None if spr in (None, 0) else spr < 0,
                    "move": (books["fd"]["main"] - fd_open[0]) if fd_open and books.get("fd", {}).get("main") is not None
                    else None})
    st_out = stale_records(stale or STALE_LOG, box, games, keys)
    for c in (q, scon):
        c.close()
    return out, st_out


def stale_records(path, box, games, keys):
    """One record per flagged prop (its first flag) of a finished game: graded at the lagging book's line and its
    prices when the flag fired; "followed" = the lagging book's last line before kickoff was the leader's new one."""
    seen, out = set(), []
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return out
    for ln in lines:
        try:
            f = json.loads(ln)
        except ValueError:
            continue
        if f["id"] in seen or f["gid"] not in games:
            continue
        seen.add(f["id"])
        b = box.get((f["gid"], f["pid"]))
        line, o, u = f["lag_now"][:3]
        val = F.stat_value(dict(zip(F.LOG_COLS, b)), f["market"]) if b else None
        fair = NR.no_vig(o, u)
        if val is None or fair is None or val == line:
            continue
        lagc = ((keys.get((f["gid"], f["pid"], f["market"])) or {}).get(f["lag"]) or {}).get("close")
        close_main = NR.main_line(NR.rungs_of(lagc)) if lagc else None
        out.append({"gid": f["gid"], "date": games[f["gid"]]["date"], "stat": f["market"], "line": line,
                    "over": val > line, "fair": fair, "books": {f["lag"]: {"rungs": [[line, o, u]], "main": line}},
                    "side": "over" if f["dir"] == "up" else "under", "followed": close_main == f["to"][0]})
    return out


def scorecard(recs, stale=()):
    """The NFL page's signals, each graded with nba_research_score's rules (NS.score)."""
    st_ = NS.score([(r, r["side"]) for r in stale], "Stale line (lagging book)",
                   "the lagging book's old line, the way the other book moved, at its price when flagged")
    if stale:
        st_["followed"] = round(sum(r["followed"] for r in stale) / len(stale), 4)
    if not recs:
        return {"props": 0, "signals": [st_]}
    n = len(recs)
    rate = lambda hn: hn[0] / hn[1] if hn[1] else None
    brier = lambda f: round(sum((f(r) - r["over"]) ** 2 for r in recs if f(r) is not None) /
                            max(1, sum(1 for r in recs if f(r) is not None)), 4)
    zs = NS.z_side
    sig = [NS.score([(r, zs(r["l10"], r["fair"])) for r in recs if r["l10"][1] >= 5 and zs(r["l10"], r["fair"])],
                    "Colored L10 box", "L10 hit rate at least 1 SD from what the price implies (the page's green/red)"),
           NS.score([(r, "over" if rate(r["l10"]) >= .7 else "under") for r in recs if r["l10"][1] >= 8 and
                     (rate(r["l10"]) >= .7 or rate(r["l10"]) <= .3)],
                    "Raw 70% L10", "L10 hit rate 70%+ one way, ignoring the price"),
           NS.score([(r, s_) for r in recs for s_ in [NS.trend_side(r)] if s_], "Trends tab", NS.TREND_RULE)]
    vals = [(r, s_) for r in recs for s_ in ("over", "under")
            for v in [NR.value_at(r["books"], r["line"], s_)] if v and v["ev"] > 0]
    sig.append(NS.score(vals, "Value > 0", "the best price beats the two books' fair price (positive EV)"))
    sig.append(NS.score([(r, "over" if r["tier"] == "soft" else "under") for r in recs if r["tier"] in ("soft", "tough")],
                        "DvP (as shown)", "soft third → over, tough third → under (this season before that day)"))
    sig.append(NS.score([(r, "under" if r["move"] > 0 else "over") for r in recs if r["move"]],
                        "Fade the line move", "the line rose since open → under; fell → over"))
    sig.append(NS.score([(r, "under") for r in recs if r["windy"] and r["stat"] in WIND_MARKETS], "Windy → under",
                        "12+ mph at an open-air stadium → under on passing and receiving props (archived weather)"))
    sig.append(NS.score([(r, "over") for r in recs if r["fav"] is True], "Favored → over",
                        "his team favored by the spread → over (every market)"))
    sig.append(NS.score([(r, "over") for r in recs if r["fav"] is False], "Underdog → over",
                        "his team the underdog → over (every market)"))
    sig.append(st_)
    return {"props": n, "nights": len({r["date"] for r in recs}), "from": min(r["date"] for r in recs),
            "to": max(r["date"] for r in recs),
            "brier": {"price (no-vig)": brier(lambda r: r["fair"]), "L10 hit rate": brier(lambda r: rate(r["l10"])),
                      "coin flip": brier(lambda r: .5)},
            "over_rate": round(sum(r["over"] for r in recs) / n, 4),
            "fair_over": round(sum(r["fair"] for r in recs) / n, 4), "signals": sig}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.environ.get("NBA_RESEARCH_OUT", str(F.HERE / "docs")))
    a = ap.parse_args()
    for attempt in range(3):          # a collector's commit can shut a long read out ("database is locked"): retry
        try:
            recs, stale = grade()
            break
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) or attempt == 2:
                raise
            time.sleep(120)
    sc = scorecard(recs, stale)
    sc["generated_at"] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    sc["nights_label"] = "game days"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / ".nfl_research_score.json.tmp"
    tmp.write_text(json.dumps(sc, separators=(",", ":")))
    os.replace(tmp, out / "nfl_research_score.json")
    print(f"nfl_research_score: {sc['props']} props over {sc.get('nights', 0)} game days -> {out}")
    for s in sc["signals"]:
        print(f"  {s['signal']:30s} n {s['n']:5d}  {s.get('rate', 0):.3f} vs {s.get('implied', 0):.3f}  "
              f"z {s.get('z', 0):+.2f}  roi {s.get('roi', 0):+.3f}  {s['verdict']}"
              + (f"  followed {s['followed']:.0%}" if "followed" in s else ""))


if __name__ == "__main__":
    main()
