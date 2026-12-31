"""ARCHIVED 2026-12-28 (README.md): the Big Games tab's list, as it was in nba_research.py. Not run by anything."""
import datetime as dt
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nba_research import LOG_COLS, game_logs, season_of

# ── an unusually big last game (the Big Games view): points, rebounds or assists far over his usual. A research list,
# never a pick: on 2023-25 tip lines the next game's over ran at the no-vig price (audit/big_game/PLAN.md: 48.6%
# against 49.2% over 4,286 games). The rule is the audit's, with its amendment 1: against his last 40 games before it
# (this season and last, 10+ of them), 2+ SD over their average and at least this far over it; or double his closing
# line for the game and this far over that
BIG_MARKETS = {"points": ("pts", 8), "rebounds": ("reb", 5), "assists": ("ast", 4)}
BIG_BASE, BIG_BASE_MIN, BIG_Z, BIG_DAYS, BIG_MINUTES = 40, 10, 2.0, 10, 10
BIG_VOL = {"points": "fga", "rebounds": "reb_ch", "assists": "pot_ast"}      # the volume behind each stat (LOG_COLS)
BACK_DAYS, BACK_TEAM_GAMES, BACK_GAMES = 14, 3, 3


def is_big(x, base, min_over, line=None):
    """(average, SD, z) when x is an unusually big game against his earlier ones (base) or that game's line, else None."""
    if x is None or len(base) < BIG_BASE_MIN:
        return None
    avg = sum(base) / len(base)
    sd = (sum((v - avg) ** 2 for v in base) / len(base)) ** .5
    if not (x >= avg + BIG_Z * sd and x - avg >= min_over) and not (line and x >= 2 * line and x - line >= min_over):
        return None
    return avg, sd, min((x - avg) / sd, 9.9) if sd else 9.9


def _days(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def games_back(mcon, rows):
    """(k, days off) when his latest game (rows: his (date, team), oldest first) is his 1st, 2nd or 3rd since
    BACK_DAYS+ days out, his team playing BACK_TEAM_GAMES+ that season while he was out; else None."""
    for k in range(1, BACK_GAMES + 1):
        if len(rows) <= k:
            return None
        (d0, _), (d1, team) = rows[-k - 1], rows[-k]
        off = _days(d0, d1)
        if off < BACK_DAYS:
            continue
        n = mcon.execute("SELECT COUNT(*) FROM games WHERE season = ? AND date > ? AND date < ? AND (home = ? OR away = ?)",
                         (season_of(d1), d0, d1, team, team)).fetchone()[0]
        return (k, off) if n >= BACK_TEAM_GAMES else None
    return None


def big_games(mcon, slate, cand, live, roster, official, seasons, trk=None, closes=None):
    """[{pid, name, team, gid, date, market, x, avg, z, ...}] — every player on a slate team whose last game (within
    BIG_DAYS of the next one, BIG_MINUTES+ minutes) was unusually big in points, rebounds or assists (is_big), the most
    unusual first; not one listed Out. slate: the page's games; cand: those and the day before's, whose finals must be in
    the box scores before a team is read (else its last game would be an old one). gid / date: his next game.
      last  [date, gid, opponent, home (1 / 0)] of the big game; l5: the stat in his last five, the big game last
      min, min_avg; vol [that game's, his average] of the volume behind the stat (BIG_VOL), None where not tracked
      back  [k, days]: his kth game (1-3) since that many days out; start: he started it, with 2 or fewer starts in the
            10 games before; was: his closing main line for it and the over's price (closes, nba_vs's cache)"""
    if mcon is None or not slate:
        return []
    final = {g for (g,) in mcon.execute("SELECT gid FROM games WHERE season IN (?, ?) AND home_pts IS NOT NULL", seasons)}
    state = lambda g: (live.get(g["gid"]) or {}).get("state")
    waiting = {t for g in cand if state(g) == "final" and g["gid"] not in final for t in (g["home"], g["away"])}
    nxt = {}                                                 # team -> its next game on the slate
    for g in sorted(slate, key=lambda g: g["utc"]):
        if state(g) not in ("final", "postponed"):
            for t in (g["home"], g["away"]):
                nxt.setdefault(t, g)
    pids = [int(k) for k, v in roster.items() if v[0] in nxt and v[0] not in waiting]
    found = []
    for i in range(0, len(pids), 400):
        chunk = pids[i:i + 400]
        cur = mcon.execute(
            "SELECT p.pid, g.date, p.team, p.min, p.pts, p.reb, p.ast, p.gid FROM player_games p JOIN games g ON g.gid = p.gid "
            f"WHERE p.pid IN ({','.join('?' * len(chunk))}) AND g.season IN (?, ?) AND p.min > 0 ORDER BY p.pid, g.date, p.gid",
            chunk + list(seasons))
        for pid, it in itertools.groupby(cur, key=lambda r: r[0]):
            rows = list(it)
            g = nxt[roster[str(pid)][0]]
            last, o = rows[-1], official.get((g["date_et"], pid))
            if not (0 < _days(last[1], g["date_et"]) <= BIG_DAYS) or last[3] < BIG_MINUTES or (o and o["status"] == "Out"):
                continue
            for m, (k, over) in BIG_MARKETS.items():
                c = ("pts", "reb", "ast").index(k) + 4
                was = ((closes or {}).get(last[7]) or {}).get(f"{pid}|{m}")
                b = is_big(last[c], [r[c] for r in rows[:-1][-BIG_BASE:] if r[c] is not None], over, was and was[0])
                if b:
                    found.append((pid, m, g, b, was, games_back(mcon, [(r[1], r[2]) for r in rows])))
    logs = game_logs(mcon, {f[0] for f in found}, seasons, trk)
    out = []
    for pid, m, g, (avg, _, z), was, back in found:
        mine = [dict(zip(LOG_COLS, r)) for r in logs[pid] if r[6]]
        last, base = mine[-1], mine[:-1][-BIG_BASE:]
        k, v = BIG_MARKETS[m][0], BIG_VOL[m]
        vols = [r[v] for r in base if r[v] is not None]
        out.append({"pid": pid, "name": roster[str(pid)][1], "team": roster[str(pid)][0], "gid": g["gid"], "date": g["date_et"],
                    "market": m, "x": int(last[k]), "avg": round(avg, 1), "z": round(z, 2),
                    "last": [last["date"], last["gid"], last["opp"], last["home"]], "l5": [int(r[k] or 0) for r in mine[-5:]],
                    "min": last["min"], "min_avg": round(sum(r["min"] for r in base) / len(base), 1),
                    "vol": [last[v], round(sum(vols) / len(vols), 1)] if last[v] is not None and len(vols) >= 5 else None,
                    "back": list(back) if back else None,
                    "start": bool(last["starter"]) and sum(1 for r in base[-10:] if r["starter"]) <= 2,
                    "was": was[:2] if was else None})
    return sorted(out, key=lambda e: (-e["z"], e["pid"], e["market"]))
