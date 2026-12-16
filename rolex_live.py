#!/usr/bin/env python3
"""ROLEX live picks: the TOP rule from NBA_ROLEX_PREREG.md, run forward on paper (no money).

Rule (frozen 2026-12-12; see "TOP5" and "Live rule" in the prereg):
  a rotation player with a role spot tonight (teammate out, himself back, new starter, sent to bench, minutes limit),
  NOT only "a teammate is back"; his projected usage moves >= 2 or he has a lineup / self-back spot;
  OVER only; projected minutes >= 20; projection >= 8% over his last-10 average;
  best FanDuel / DraftKings main line with model EV >= 20%; one pick per player per night.
Picks are pinged (ntfy) the moment they qualify, since the edge fades toward tip (see the prereg).

  python3 rolex_live.py pick  [--dry]     # every 5 min on game days: new picks -> log + ping
  python3 rolex_live.py grade [--dry]     # each morning: grade last night from box scores, ping the record
"""
import datetime as dt
import json
import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

ENGINE = Path(os.environ.get("NBA_ENGINE", Path(__file__).resolve().parent))
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nba_rolex as R                                                         # noqa: E402

NR = R.NR
HERE = Path(__file__).resolve().parent
LOG = Path(os.environ.get("ROLEX_LOG", HERE / "rolex_picks.jsonl"))
MATCHUP = os.environ.get("ROLEX_MATCHUP", str(ENGINE / "nba_matchup.sqlite"))
LINES = os.environ.get("ROLEX_LINES", str(ENGINE / "nba_lines.sqlite"))
NEWS = os.environ.get("ROLEX_NEWS", str(ENGINE / "nba_news.sqlite"))
UD = os.environ.get("ROLEX_UD", "/home/ubuntu/tennis-odds-collector/underdog_nba_log.jsonl")
FIT = HERE / "audit/rolex/fit_2025_26.json"
NAMES = HERE / "rolex_names.json"
SEEN = Path(os.environ.get("ROLEX_SEEN", HERE / "rolex_seen.json"))      # first sightings, as the backtest locks them
CANDS = Path(os.environ.get("ROLEX_CANDS", HERE / "rolex_cands.jsonl"))   # every first sighting (forward data for new rules)
EV_CUT, MIN_PROJ, USG_MOVE = 0.20, 20.0, 2.0
# 12-16 (audit/rolex/combos): on games to 11-24 rebounds overs made +0.2% and combos +2.7% against points +3.4%, assists
# +8.6%, threes +12.2%; dropping them held on 11-25..12-11 and 12-12..12-15. Rebounds and combos are still logged (cands).
PICK_MARKETS = ("points", "assists", "threes")
RULE = "all_overs"      # 12-16 user: every model over (EV >= 5%, first sighting); the old TOP rule kept as a "top" flag
ET, LOCAL = ZoneInfo("America/New_York"), dt.timezone(dt.timedelta(hours=-6))     # user: Alberta, UTC-6 all year
MKT = {"points": "PTS", "rebounds": "REB", "assists": "AST", "threes": "3PM", "pra": "PRA", "pts_reb": "PR", "pts_ast": "PA", "reb_ast": "RA"}
SPOT_WORDS = {"teammate_out": "out", "self_back": "back from injury", "new_starter": "new starter",
              "to_bench": "moved to bench", "limit": "minutes limit"}


def qualifies(spots, usg0, usg1, side, proj_min, ev):
    """The frozen TOP rule for one candidate (pure; unit-tested)."""
    kinds = {k for k, _j in spots}
    if not kinds or kinds == {"teammate_back"}:
        return False
    du = (usg1 - usg0) if usg0 is not None and usg1 is not None else 0.0
    if abs(du) < USG_MOVE and not kinds & {"new_starter", "to_bench", "self_back"}:
        return False
    return side == "over" and proj_min >= MIN_PROJ and ev >= EV_CUT


def american(dec):
    return f"+{round((dec - 1) * 100)}" if dec >= 2 else f"-{round(100 / (dec - 1))}"


def board(lines_db, now):
    """Tonight's games and current prices from the live board: {gid: (tip, home, away)}, {(gid,pid,stat,book): st},
    and names {pid: player}."""
    c = sqlite3.connect(f"file:{lines_db}?mode=ro", uri=True, timeout=30)
    games, st, names = {}, defaultdict(dict), {}
    for book, gid, tip, home, away, pid, player, stat, line, side, odds in c.execute(
            "SELECT book, gid, tip_utc, home, away, pid, player, stat, line, side, odds FROM board"):
        tip = tip.replace("Z", "")[:19]
        if tip <= now or odds is None or pid is None:
            continue
        games[gid] = (tip, home, away)
        names[pid] = player
        if stat in R.MARKETS:
            st[(gid, pid, stat, book)][(round(line, 1), side)] = odds
    return games, st, names


def et_date(tip):
    return dt.datetime.fromisoformat(tip).replace(tzinfo=dt.timezone.utc).astimezone(ET).date().isoformat()


def local_time(tip):
    return dt.datetime.fromisoformat(tip).replace(tzinfo=dt.timezone.utc).astimezone(LOCAL).strftime("%-I:%M%p").lower()


def logged():
    if not LOG.exists():
        return []
    return [json.loads(x) for x in LOG.read_text().splitlines() if x.strip()]


def ping(body, dry, priority="high"):
    print(body)
    if dry or os.environ.get("ROLEX_QUIET"):                    # 12-16 user: no more pings, log quietly
        return
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return
    import requests
    requests.post(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), timeout=15,
                  headers={"Title": "Pickz ROLEX", "Priority": priority})


def pick(dry=False, now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat()[:19]
    import time
    for i in range(6):                                              # the lines DB is busy at times: wait, not skip
        try:
            games, st, bnames = board(LINES, now)
            break
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) or i == 5:
                raise
            time.sleep(10)
    if not games:
        print(now, "no games on the board")
        return []
    R.URI = "mode=ro"
    dates = {et_date(t) for t, _h, _a in games.values()}
    since = (dt.date.fromisoformat(min(dates)) - dt.timedelta(days=3)).isoformat()
    fitd = json.load(open(FIT))
    rows, prev = R.load_box(MATCHUP, "2026-27"), R.load_box(MATCHUP, "2025-26")
    groups = R.groups_of(prev)
    groups.update(R.groups_of(rows))
    priors = NR.Priors(prev, groups)
    h = R.Hist(rows)
    team_of = defaultdict(set)
    for r in rows:
        team_of[r["pid"]].add(r["team"])
    pairs = [tuple(x) for x in json.load(open(NAMES))] + list(bnames.items())
    names = R.Names(None, team_of, pairs=pairs)
    pname = dict(pairs)
    lineups, limits = defaultdict(list), defaultdict(list)
    if Path(UD).exists():
        ud_ev, _unparsed = R.parse_underdog(UD, names, None)
        for e in ud_ev:
            if e[2] in dates:
                (lineups[(e[1], e[2])] if e[0] == "lineup" else limits[(e[1], e[2])]).append(
                    (e[3], e[4]) if e[0] == "lineup" else (e[3], e[0], e[4]))
        for v in list(lineups.values()) + list(limits.values()):
            v.sort(key=lambda x: x[0])
    reps = R.Reports(NEWS, since=since)
    done = {(x["date"], x["pid"], x["market"]) for x in logged()}
    seen = set(tuple(x) for x in json.loads(SEEN.read_text())) if SEEN.exists() else set()
    new, cands = [], []
    for gid, (tip, home, away) in sorted(games.items(), key=lambda g: g[1][0]):
        date = et_date(tip)
        for team, opp in ((home, away), (away, home)):
            prior = h.before(team, date)
            if len(prior) < 5:
                continue
            recent = {p for _d, _g, b in prior[-10:] for p, r in b.items() if r["min"] > 0}
            rot = h.rotation(team, date)
            team_used = sum(sum(r["fga"] + 0.44 * r["fta"] for r in b.values()) for _d, _g, b in prior) / len(prior)
            prev_rep = reps.at(prior[-1][0], team, "9999")
            _sig, active, absent, back, starters, lim = R.team_news(h, reps, lineups, limits, team, date, now,
                                                                    recent, rot, prev_rep)
            adj = R.project_spots(h, priors, groups, fitd, team, date, active, absent, back, starters, lim)
            team_spots = [("teammate_out", n, x) for x in absent if (n := h.streak_out(team, date, x) + 1) <= R.MAX_J]
            team_spots += [("teammate_back", rg[0], x) for x, rg in back.items()]
            for p, (v, why) in adj.items():
                spots_x = [(k, j, x) for k, j, x in team_spots if x != p] + [(k, j, p) for k, j in why]
                spots = sorted({(k, j) for k, j, _x in spots_x})
                used0 = sum(b[p]["fga"] + 0.44 * b[p]["fta"] for _d, _g, b in prior[-5:] if p in b)
                min0 = sum(b[p]["min"] for _d, _g, b in prior[-5:] if p in b)
                u0, u1 = R.usage(used0, min0, team_used), R.usage(v["fga"] + 0.44 * v["fta"], v["min"], team_used)
                take = []
                for market, col in R.MARKETS.items():
                    m10 = R.last_mean(h, team, date, p, col)
                    mu = v[col]
                    if not m10 or m10 <= 0 or not spots:
                        continue
                    side = "over" if mu >= m10 * (1 + R.DIR_PCT) else "under" if mu <= m10 * (1 - R.DIR_PCT) else None
                    if not side or (date, p, market, side) in seen:
                        continue
                    cand = []
                    for book in ("fd", "dk"):
                        rung = R.main_rung(st.get((gid, p, market, book), {}))
                        if not rung:
                            continue
                        line, o, u = rung
                        price = o if side == "over" else u
                        cand.append((R.p_side(mu, market, line, side) * price - 1, book, line, o, u, price))
                    if not cand or max(cand)[0] < R.EV_MIN:
                        continue
                    # the backtest locks a bet at its first sighting with EV >= EV_MIN; a later, better price is not
                    # taken (12-14: picks made when the edge crept up late went 1-3)
                    seen.add((date, p, market, side))
                    ev, book, line, o, u, price = max(cand)
                    cands.append({"date": date, "gid": gid, "team": team, "opp": opp, "pid": p, "market": market,
                                  "side": side, "line": line, "over": o, "under": u, "price": price, "book": book,
                                  "ev": round(ev, 4), "mu": round(mu, 2), "last10": round(m10, 2), "min": round(v["min"], 1),
                                  "base_min": round(v["base_min"], 1), "usg0": u0 and round(u0, 1),
                                  "usg1": u1 and round(u1, 1), "spots": spots, "seen_at": now, "tip": tip})
                    if side == "over" and market in PICK_MARKETS and (date, p, market) not in done:
                        take.append((ev, market, book, line, o, mu, m10, qualifies(spots, u0, u1, side, v["min"], ev)))
                why_txt = []
                for k, j, x in spots_x:
                    if k == "teammate_back":
                        continue
                    who = pname.get(x, str(x)) if x != p else ""
                    why_txt.append(f"{who + ' ' if who else ''}{SPOT_WORDS[k]} (game {j})")
                for ev, market, book, line, o, mu, m10, top in take:
                    rec = {"date": date, "gid": gid, "team": team, "opp": opp, "pid": p, "player": pname.get(p, str(p)),
                           "market": market, "side": "over", "line": line, "price": o, "book": book, "ev": round(ev, 4),
                           "mu": round(mu, 2), "last10": round(m10, 2), "min": round(v["min"], 1),
                           "base_min": round(v["base_min"], 1), "usg0": u0 and round(u0, 1), "usg1": u1 and round(u1, 1),
                           "spots": spots, "why": why_txt, "picked_at": now, "tip": tip, "top": top}
                    new.append(rec)
                    done.add((date, p, market))
    if not dry:
        SEEN.write_text(json.dumps(sorted(seen)))
        with open(CANDS, "a") as f:
            for c in cands:
                f.write(json.dumps(c) + "\n")
    for rec in new:
        if not dry:
            with open(LOG, "a") as f:
                f.write(json.dumps(rec) + "\n")
        ping(f"{rec['player']} ({rec['team']}) OVER {rec['line']} {MKT[rec['market']]} {american(rec['price'])} "
             f"{'DK' if rec['book'] == 'dk' else 'FD'}\n"
             f"Why: {'; '.join(rec['why'][:3]) or 'role change'}\n"
             f"Proj {rec['mu']:.1f} (last 10: {rec['last10']:.1f}), {rec['min']:.0f} min, edge {100 * rec['ev']:.0f}%\n"
             f"vs {rec['opp']}, tip {local_time(rec['tip'])}. Paper test, 1 unit.", dry)
    print(now, f"{len(games)} games, {len(cands)} first sightings, {len(new)} new picks")
    return new


def grade(dry=False):
    R.URI = "mode=ro"
    picks = logged()
    if not picks:
        return
    c = sqlite3.connect(f"file:{MATCHUP}?mode=ro", uri=True, timeout=30)
    box = {(g, p): r for g, p, *r in c.execute("SELECT gid, pid, min, pts, reb, ast, fg3m FROM player_games")}
    col = {"points": 1, "rebounds": 2, "assists": 3, "threes": 4}
    if CANDS.exists():                                    # the forward record of every first sighting
        cs, ch = [json.loads(x) for x in CANDS.read_text().splitlines() if x.strip()], False
        for x in cs:
            r = box.get((x["gid"], x["pid"]))
            if "u" in x or r is None:
                continue
            ch = True
            x["actual"] = r[col[x["market"]]] if r[0] else None
            x["u"], x["win"] = R.grade(x["actual"], x["line"], x["side"], x["price"]) if r[0] else (0.0, None)
        if ch and not dry:
            CANDS.write_text("".join(json.dumps(x) + "\n" for x in cs))
    changed, lines = False, []
    for x in picks:
        if "u" in x:
            continue
        r = box.get((x["gid"], x["pid"]))
        if r is None:
            continue
        changed = True
        if not r[0]:
            x["u"], x["win"], x["actual"] = 0.0, None, None                       # DNP: void
        else:
            x["actual"] = r[col[x["market"]]]
            x["u"], x["win"] = R.grade(x["actual"], x["line"], x["side"], x["price"])
        mark = ("VOID" if x["actual"] is None else "PUSH") if x["win"] is None else ("W" if x["win"] else "L")
        lines.append(f"{mark} {x['player']} o{x['line']} {MKT[x['market']]}: {x['actual']}")
    if not changed:
        return
    if not dry:
        LOG.write_text("".join(json.dumps(x) + "\n" for x in picks))
    g = [x for x in picks if "u" in x and x["win"] is not None and "top" in x]   # the all-overs rule (from 12-16) only
    w = sum(1 for x in g if x["win"])
    units = sum(x["u"] for x in g)
    rec = f"\nRecord so far: {w}-{len(g) - w}, {units:+.2f} units ({100 * units / len(g):+.1f}% ROI)" if g else ""
    ping("Last night:\n" + "\n".join(lines) + rec, dry, "default")


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    {"pick": pick, "grade": grade}[sys.argv[1]](dry=dry)
