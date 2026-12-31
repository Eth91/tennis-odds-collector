#!/usr/bin/env python3
"""audit/big_game/PLAN.md: after an unusually big game (points, rebounds or assists), how does his next game go against
the line? 2023-24 and 2024-25 tip lines. Read-only; prints the tables and writes JSON.

    python3 audit/big_game/test_next_game.py LOADER_DIR GAMELOGS ODDS OUT [--or-line]
      LOADER_DIR  a folder with nba_roles_l3.py (git show 86566ba0d9:nba_roles_l3.py), for its tip_lines
"""
import datetime as dt
import json
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), sys.argv[1]]
import nba_roles_l3 as L3                                                      # noqa: E402

GAMELOGS, ODDS, OUT = sys.argv[2:5]
OR_LINE = "--or-line" in sys.argv                                             # amendment 1
SEASONS = ("2023-24", "2024-25")
STAT = {"points": "pts", "rebounds": "reb", "assists": "ast"}
MIN_DIFF = {"points": 8, "rebounds": 5, "assists": 4}
LAG = {"points": 2, "rebounds": 1, "assists": 1}
BASE_N, BASE_MIN, Z, NEXT_DAYS = 40, 10, 2.0, 10


def days(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def mean_sd(xs):
    m = sum(xs) / len(xs)
    return m, (sum((x - m) ** 2 for x in xs) / len(xs)) ** .5


def prev_season(s):
    y = int(s[:4]) - 1
    return f"{y}-{str(y + 1)[2:]}"


def load():
    c = sqlite3.connect(f"file:{GAMELOGS}?mode=ro", uri=True)
    by = defaultdict(list)
    for r in c.execute("SELECT player_id, season, date, min, pts, reb, ast, fga FROM logs_full WHERE min > 0 ORDER BY date, game_id"):
        by[r[0]].append(dict(zip(("pid", "season", "date", "min", "pts", "reb", "ast", "fga"), r)))
    return by


def rows(by, lines):
    """Every (game, next game) pair with a tip line in the stat for the next game; big = the first was big."""
    out = []
    for pid, gs in by.items():
        for i in range(len(gs) - 1):
            g, nx = gs[i], gs[i + 1]
            if g["season"] not in SEASONS or nx["season"] != g["season"] or days(g["date"], nx["date"]) > NEXT_DAYS:
                continue
            base = [b for b in gs[:i] if b["season"] in (g["season"], prev_season(g["season"]))][-BASE_N:]
            if len(base) < BASE_MIN:
                continue
            this = [b for b in gs[:i] if b["season"] == g["season"]]
            back = len(this) < 3 or days(gs[i - 1]["date"], g["date"]) >= 14
            mn = g["min"] - sum(b["min"] for b in base) / len(base)
            sh = (g["fga"] or 0) - sum(b["fga"] or 0 for b in base) / len(base)
            for m, k in STAT.items():
                ln = lines.get((nx["date"], pid, m))
                if not ln:
                    continue
                avg, sd = mean_sd([b[k] for b in base])
                big = g[k] >= avg + Z * sd and g[k] - avg >= MIN_DIFF[m]
                was = lines.get((g["date"], pid, m))
                if OR_LINE and was and g[k] >= 2 * was[0] and g[k] - was[0] >= MIN_DIFF[m]:
                    big = True
                why = "Back" if back else "Minutes" if mn >= 6 else "Shots" if m == "points" and sh >= 5 else "Plain"
                out.append({"pid": pid, "market": m, "season": g["season"], "date": nx["date"], "big": big, "x": g[k],
                            "avg": avg, "line": ln[0], "over": ln[1], "nv": ln[3], "y": nx[k], "why": why,
                            "lag": None if not was else "moved little" if ln[0] - was[0] < LAG[m] else "moved",
                            "twice": None if not was else g[k] >= 2 * was[0]})
    return out


def summary(ev):
    dec = [e for e in ev if e["y"] != e["line"]]
    if not dec:
        return None
    hit = sum(e["y"] > e["line"] for e in dec) / len(dec)
    fair = sum(e["nv"] for e in dec) / len(dec)
    roi = sum(0 if e["y"] == e["line"] else e["over"] - 1 if e["y"] > e["line"] else -1 for e in ev) / len(ev)
    return {"n": len(ev), "over": hit, "fair": fair, "gap": hit - fair, "roi": roi,
            "minus_line": sum(e["y"] - e["line"] for e in ev) / len(ev)}


def ci(ev, key="gap", reps=1000, seed=7):
    """95% interval, resampling dates."""
    rnd, by = random.Random(seed), defaultdict(list)
    for e in ev:
        by[e["date"]].append(e)
    ds, vals = sorted(by), []
    for _ in range(reps):
        s = summary([e for d in (rnd.choice(ds) for _ in ds) for e in by[d]])
        if s:
            vals.append(s[key])
    vals.sort()
    return [vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]]


def ladder(big, ctl):
    """How often the next game reaches 1.5x and 2x its line: after a big game, and the control weighted to the same
    stat, season and line (only lines the control has)."""
    cells = defaultdict(list)
    for e in ctl:
        cells[(e["market"], e["season"], e["line"])].append(e)
    use = [e for e in big if cells.get((e["market"], e["season"], e["line"]))]
    out = {"n": len(use)}
    for k in (1.5, 2.0):
        a = sum(e["y"] >= k * e["line"] for e in use) / len(use) if use else None
        rate = {c: sum(x["y"] >= k * x["line"] for x in xs) / len(xs) for c, xs in cells.items()}
        b = sum(rate[(e["market"], e["season"], e["line"])] for e in use) / len(use) if use else None
        out[f"{k}x"] = [a, b]
    return out


def main():
    lines = L3.tip_lines(GAMELOGS, ODDS)
    ev = rows(load(), lines)
    big, ctl = [e for e in ev if e["big"]], [e for e in ev if not e["big"]]
    res = {"pairs": len(ev), "big": len(big), "control": summary(ctl), "slices": {}}
    slices = [("All", big, ctl)]
    for m in STAT:
        slices.append((m, [e for e in big if e["market"] == m], [e for e in ctl if e["market"] == m]))
    for w in ("Back", "Minutes", "Shots", "Plain"):
        slices.append((f"why {w}", [e for e in big if e["why"] == w], ctl))
    for v in ("moved little", "moved"):
        slices.append((f"line {v}", [e for e in big if e["lag"] == v], ctl))
    for v in (True, False):
        slices.append((f"2x his line {v}", [e for e in big if e["twice"] is v], ctl))
    print(f"{len(ev)} pairs, {len(big)} big games; control {res['control']}")
    for name, b, c in slices:
        s = summary(b)
        if not s:
            continue
        per = {y: summary([e for e in b if e["season"] == y]) for y in SEASONS}
        lad = ladder(b, c)
        ok = all(p and p["n"] >= 75 and p["gap"] >= .03 for p in per.values())
        res["slices"][name] = {**s, "gap_ci": ci(b), "roi_ci": ci(b, "roi"), "seasons": per, "ladder": lad, "passes": ok}
        g = res["slices"][name]
        seas = " / ".join("%d: %+.1f%%" % (p["n"], 100 * p["gap"]) if p else "-" for p in per.values())
        print(f"{name:22s} n {s['n']:5d}  over {s['over']:.1%} v fair {s['fair']:.1%}  gap {s['gap']:+.1%} "
              f"[{g['gap_ci'][0]:+.1%}, {g['gap_ci'][1]:+.1%}]  ROI {s['roi']:+.1%} [{g['roi_ci'][0]:+.1%}, {g['roi_ci'][1]:+.1%}]  "
              f"y-line {s['minus_line']:+.2f}  by season {seas}  "
              f"1.5x {lad['1.5x'][0]:.1%} v {lad['1.5x'][1]:.1%}  2x {lad['2.0x'][0]:.1%} v {lad['2.0x'][1]:.1%}  {'PASS' if ok else ''}")
    Path(OUT).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
