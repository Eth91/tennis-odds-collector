"""Blind overs vs blind unders on NBA player props, each book on its own, at the tip ("closing") snapshot, main line only.
Read-only over basketball_nba_odds_hist.sqlite (props, snap_kind 'tip') and nba_gamelogs.sqlite (logs_full)."""
import json
import sqlite3
import sys
from collections import defaultdict

sys.path.insert(0, "/Users/ethandown/nba-engine")
import nba_margin_refit as MR  # noqa: E402  (its norm(): the same name matching the earlier tests used)

ODDS = "/Users/ethandown/nba-engine/basketball_nba_odds_hist.sqlite"
LOGS = "/Users/ethandown/nba-engine/nba_gamelogs.sqlite"
MKT = {"player_points": ("pts",), "player_rebounds": ("reb",), "player_assists": ("ast",), "player_threes": ("fg3m",),
       "player_points_rebounds_assists": ("pts", "reb", "ast"), "player_points_rebounds": ("pts", "reb"),
       "player_points_assists": ("pts", "ast"), "player_rebounds_assists": ("reb", "ast")}

g = sqlite3.connect(f"file:{LOGS}?mode=ro", uri=True)
box = {}
for d, pl, mn, pts, reb, ast, fg3m in g.execute("SELECT date, player, min, pts, reb, ast, fg3m FROM logs_full"):
    if mn and mn > 0:
        box[(d, MR.norm(pl))] = {"pts": pts or 0, "reb": reb or 0, "ast": ast or 0, "fg3m": fg3m or 0}

o = sqlite3.connect(f"file:{ODDS}?immutable=1", uri=True)
raw = defaultdict(dict)        # (book, date, player, market) -> {line: [over, under]}
q = ("SELECT book, game_date, player, market, line, side, price FROM props WHERE snap_kind = 'tip' AND price IS NOT NULL "
     "AND line IS NOT NULL AND market IN (%s)" % ",".join("?" * len(MKT)))
for b, d, pl, m, line, side, price in o.execute(q, tuple(MKT)):
    raw[(b, d, pl, m)].setdefault(float(line), [None, None])[0 if side == "over" else 1] = float(price)


def main_rung(lines):
    both = {l: v for l, v in lines.items() if v[0] and v[1]}
    if not both:
        return None
    l = min(both, key=lambda x: (abs(both[x][0] - 2.0), x))
    return l, both[l][0], both[l][1]


acc = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0.0, 0.0, 0.0]))   # key -> side -> [n, wins, pushes, units, implied, n_lines]
for (b, d, pl, m), lines in raw.items():
    r = main_rung(lines)
    a = box.get((d, MR.norm(pl)))
    if not r or a is None:
        continue
    line, ov, un = r
    actual = sum(a[s] for s in MKT[m])
    season = d[:4] if d[5:7] >= "10" else str(int(d[:4]) - 1)
    playoff = (d[5:7] in ("04", "05", "06") and d[5:] >= "04-19")
    for key in [(b, "all"), (b, m), (b, "season " + season), (b, "playoffs" if playoff else "regular"), ("ALL BOOKS", "all"),
                ("ALL BOOKS", m)]:
        for side, price in (("over", ov), ("under", un)):
            s = acc[key][side]
            s[0] += 1
            s[4] += 1 / price
            if actual == line:
                s[2] += 1
                continue
            win = actual > line if side == "over" else actual < line
            s[1] += win
            s[3] += (price - 1) if win else -1.0

out = {}
for key in sorted(acc):
    row = {}
    for side in ("over", "under"):
        n, w, p, u, imp, _ = acc[key][side]
        dec = n - p
        row[side] = {"n": n, "win%": round(100 * w / dec, 2) if dec else None, "roi%": round(100 * u / n, 2) if n else None,
                     "avg implied%": round(100 * imp / n, 2) if n else None}
    out[" | ".join(key)] = row
json.dump(out, open(sys.argv[1], "w"), indent=1)
for k, v in out.items():
    print(f"{k:48s} n={v['over']['n']:7d}  OVER win {v['over']['win%']}% roi {v['over']['roi%']}%   "
          f"UNDER win {v['under']['win%']}% roi {v['under']['roi%']}%")
