"""DraftKings prop collector — a second soft book vs the same Pinnacle sharp anchor.

Adding a book multiplies the direct edges the ledger can find (each book shades
different props) AND lets the ledger take the BEST price across books for the same
line. Writes into the same fd_lines table (sport, event, player, stat, line, side,
odds) with book='dk', so bet_ledger's existing flag() logic picks it up unchanged.

DK's public JSON sits behind Akamai TLS-fingerprint blocking, so we use curl_cffi's
browser impersonation (a normal requests/urllib UA gets 403). Endpoint:
  sportscontent/dkusco/v1/leagues/{lg}/categories/{cat}/subcategories/{sub}
returns markets + selections; we map each player O/U prop to our stat keys.

    python dk_collect.py            # MLB + WNBA current boards -> fd_lines(book='dk')
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sqlite3
from pathlib import Path

from curl_cffi import requests as cr

HERE = Path(__file__).resolve().parent
DB = Path(os.environ.get("FD_DB", HERE / "fanduel_props.sqlite"))
B = "https://sportsbook-nash.draftkings.com/api/sportscontent/dkusco/v1"
H = {"Referer": "https://sportsbook.draftkings.com/", "Accept": "application/json"}

# DK subcategory name (lowercased, trailing ' o/u' stripped) -> our stat key. Must
# match the Pinnacle collectors' keys so the ledger joins them. Player identity comes
# from each selection's participants[0] (type='Player') — NOT the market name — so
# game/team totals ('Total Total Bases', team-inning markets) are excluded structurally.
STAT_MAP = {
    "strikeouts thrown": "strikeouts", "outs recorded": "outs", "pitching outs": "outs",
    "pitcher outs": "outs", "outs": "outs",
    # pitcher run-prevention markets (edge hunt 2026-07-22): DK posts these O/U for the starter, so
    # collecting them lets us forward-test the 'line-above-recent -> under' signal on REAL soft lines.
    "earned runs allowed": "earned_runs", "walks allowed": "walks", "hits allowed": "hits_allowed",
    "total bases": "total_bases", "hits": "hits",
    "hits + runs + rbis": "hrr",
    "home runs": "home_runs", "rbis": "rbis", "stolen bases": "stolen_bases",
    "points": "points", "rebounds": "rebounds", "assists": "assists",
    "threes": "threes", "threes made": "threes", "3-pointers made": "threes",
    "made threes": "threes",
    "pts + reb + ast": "pra", "points + rebounds + assists": "pra",
    "pts + reb": "pts_reb", "points + rebounds": "pts_reb",
    "pts + ast": "pts_ast", "points + assists": "pts_ast",
    "reb + ast": "reb_ast", "rebounds + assists": "reb_ast",
    "double-double": "double_double", "triple-double": "triple_double",
}
YES_NO = {"double_double", "triple_double"}        # one "Yes" price per player (a "No" if posted): stored as o/u 0.5
LEAGUES = {"mlb": "84240", "wnba": "94682",
           "nba": "42648"}   # NBA port P1: idles until Oct; STAT_MAP already covers bball

# ENDPOINT HEALTH (2026-08-31). A zero-row cycle had FIVE causes that all printed the same
# "dk wnba: 0 lines", and only two of them are faults. Downstream staleness cannot tell them
# apart either — during an off-week there is nothing fresh to be stale relative to — so the
# status is decided HERE, at the request, and printed as a machine-readable DKSTATUS line:
#   ok          200; player-prop subcategories present; rows collected
#   no_markets  200, but DK offers no player-prop subcategory yet. NORMAL well before a slate:
#               measured 2026-08-31, WNBA (next game +17d) and NBA (+50d) both sat here with 0
#               mapped subcategories while MLB, in season, returned 3,640 rows through this same
#               code path. Benign — do not page.
#   no_lines    200 and subcategories mapped, but every selection was filtered out. Suspicious.
#   partial     200 root, but >=1 subcategory fetch failed. These used to be swallowed whole.
#   blocked     403/401 — Akamai refusing this IP. THE fault worth paging for. The Oracle VM has
#               been permanently in this state since 2026-07-16 (every impersonate target, not
#               fingerprint drift), which is why collection lives on this Mac at all.
#   error       any other transport failure (timeout, DNS, 5xx)
LAST = {}


def _classify_exc(e):
    """blocked (a refusal, page-worthy) vs error (transport noise)."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    return "blocked" if code in (401, 403) else "error"


def probe(lg):
    """ONE league-root GET -> status. Cheap enough to run every cycle including quiet hours,
    which is the point: a block that starts at 02:00 must not stay invisible until 06:00."""
    try:
        root = _get(f"{B}/leagues/{lg}")
    except Exception as e:                                            # noqa: BLE001
        return _classify_exc(e)
    mapped = [s for s in root.get("subcategories", [])
              if _stat_key(s["name"]) and s.get("categoryId") is not None]
    return "ok" if mapped else "no_markets"


# DK milestone rung label: "15+", "8+". Anchored so a player name or an "Over 14.5" can
# never match, which is what keeps the 1206 handicap market out of the points ladder.
_MILESTONE = re.compile(r"\d+(?:\.\d+)?\+")


def _stat_key(subcat_name):
    return STAT_MAP.get(re.sub(r"\s*o/u\s*$", "", subcat_name.strip().lower()))


def _get(url):
    r = cr.get(url, impersonate="chrome124", timeout=30, headers=H)
    r.raise_for_status()
    return r.json()


def _dec(sel):
    try:
        return float(sel["displayOdds"]["decimal"])
    except (KeyError, TypeError, ValueError):
        return None


def _player(sel):
    """Player name from a selection's participants, or None if it isn't a player prop."""
    for p in sel.get("participants") or []:
        if p.get("type") == "Player" and p.get("name"):
            return p["name"]
    return None


def collect_league(sport, lg):
    root = _get(f"{B}/leagues/{lg}")
    subs = {s["id"]: (s["name"], s.get("categoryId")) for s in root.get("subcategories", [])}
    # PRE-GAME events only: skip STARTED/live games, whose in-play line churn was firing false
    # "opening line" alerts for the game being played right now. DK gives an explicit status;
    # fall back to startEventDate (7-digit fraction, so trim to seconds before parsing).
    now = dt.datetime.now(dt.timezone.utc)
    events = {}
    for e in root.get("events", []):
        st = (e.get("status") or "").upper()
        if st and st != "NOT_STARTED":
            continue
        if not st:
            sd = (e.get("startEventDate") or "")[:19]
            try:
                if sd and dt.datetime.fromisoformat(sd).replace(tzinfo=dt.timezone.utc) <= now:
                    continue
            except ValueError:
                pass
        events[e["id"]] = e.get("name", "")
    rows, seen = [], set()          # seen = (marketId, side) — dedupe repeated subcats
    mapped = subfail = 0
    for sid, (sname, cat) in subs.items():
        key = _stat_key(sname)
        if not key or cat is None:
            continue
        mapped += 1
        try:
            j = _get(f"{B}/leagues/{lg}/categories/{cat}/subcategories/{sid}")
        except Exception:
            subfail += 1        # COUNTED, not silent. A 403 here used to be indistinguishable
            continue            # from "DK posts no such market" — both yielded 0 rows.
        emkt = {m["id"]: m.get("eventId") for m in j.get("markets", [])}
        for sel in j.get("selections", []):
            raw = (sel.get("label") or "").strip()
            label = raw.lower()
            pts, dec, player = sel.get("points"), _dec(sel), _player(sel)
            side = "over" if label.startswith("over") else \
                   "under" if label.startswith("under") else None
            # MILESTONE RUNGS. DK posts its alt ladder as one-sided "15+" selections with NO
            # `points` value, so the over/under label test dropped all of them — 459 WNBA points
            # selections per cycle, which is why the board only ever had DK's main line.
            #
            # The discriminator is deliberately narrow. Category 1206 is a player-vs-player
            # HANDICAP market whose `points` holds a spread (-6.5), not a total; accepting it as a
            # points line would poison the model far worse than missing the milestones. Requiring
            # BOTH a bare "<number>+" label AND points=None excludes it structurally.
            if side is None and pts is None and _MILESTONE.fullmatch(raw):
                side = "over"
                pts = float(raw[:-1]) - 0.5     # "15+" == 15 or more == over 14.5
            if side is None and pts is None and key in YES_NO and label in ("yes", "no"):
                side, pts = ("over" if label == "yes" else "under"), 0.5
            if side is None or pts is None or dec is None or not player:
                continue
            # Dedupe on the RUNG, not the market. A milestone ladder is many overs inside ONE
            # marketId (Carleton: 6+/8+/10+/12+/14+/15+/18+/20+/25+ all under market 356486642),
            # so keying on (marketId, side) collapsed the whole ladder to its first rung — which is
            # why the fix above still only yielded her 6+. Including the line keeps the original
            # intent (the same rung surfacing in both 'X' and 'X O/U' still dedupes).
            k = (sel.get("marketId"), side, round(float(pts), 1))
            if k in seen:
                continue
            eid = emkt.get(sel.get("marketId"))
            if eid not in events:      # market's game is live/started (pre-game filter above) — skip
                continue
            seen.add(k)
            rows.append((sport, events[eid], player, key, float(pts), side, dec))
    LAST[sport] = {"mapped": mapped, "subfail": subfail}
    return rows


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--wnba", action="store_true", help="WNBA only (skip MLB) — for the resilient loop")
    ap.add_argument("--probe", action="store_true",
                    help="health only: one root GET per league, print DKSTATUS, write nothing")
    a = ap.parse_args()
    leagues = {"wnba": LEAGUES["wnba"]} if a.wnba else LEAGUES
    if a.probe:
        for sport, lg in leagues.items():
            print(f"DKSTATUS {sport}={probe(lg)}")
        return
    ts = dt.datetime.now(dt.timezone.utc).replace(microsecond=0, tzinfo=None).isoformat()
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS fd_lines (
        collected_at TEXT, sport TEXT, event TEXT, player TEXT, stat TEXT, line REAL,
        side TEXT, odds REAL)""")
    cols = {c[1] for c in con.execute("PRAGMA table_info(fd_lines)")}
    if "book" not in cols:
        con.execute("ALTER TABLE fd_lines ADD COLUMN book TEXT DEFAULT 'fd'")
    total = 0
    for sport, lg in leagues.items():
        try:
            rows = collect_league(sport, lg)
        except Exception as e:
            print(f"dk {sport}: skipped ({str(e)[:60]})")
            print(f"DKSTATUS {sport}={_classify_exc(e)}")
            continue
        con.executemany("INSERT INTO fd_lines (collected_at,sport,event,player,stat,line,"
                        "side,odds,book) VALUES (?,?,?,?,?,?,?,?,'dk')",
                        [(ts, *r) for r in rows])
        con.commit()
        total += len(rows)
        print(f"dk {sport}: {len(rows)} lines")
        d = LAST.get(sport, {})
        status = ("partial" if d.get("subfail") else
                  "no_markets" if not d.get("mapped") else
                  "ok" if rows else "no_lines")
        print(f"DKSTATUS {sport}={status} mapped={d.get('mapped', 0)} "
              f"subfail={d.get('subfail', 0)} rows={len(rows)}")
    con.close()
    print(f"[{ts}] DraftKings {total} lines -> {DB}")


if __name__ == "__main__":
    main()
