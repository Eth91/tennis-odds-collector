#!/usr/bin/env python3
"""MINX (NBA_ROLEX_PREREG.md "MINX"): minutes tonight from the context around a player, not only his last 5.

Features (all from games before the date, plus tonight's who-is-out and projected starters) feed a ridge
regression fit once on 2025-26 (`fit`), coefficients saved as JSON; `Minx.predict` is pure Python (the VM has no
numpy). The pieces the live losses pointed at:
  - full-strength base: each recent game's minutes less the bump he got from teammates missing that night;
  - returning minutes: teammates back tonight who were missing in his recent games (LaMelo back);
  - role tonight: projected starter (last game's five, out removed, regulars back) against his recent role,
    and his own averages as a starter and off the bench (a starter losing the job);
  - blowout risk from point differentials, rest, his own return, rotation crowding.

    python3 rolex_minx.py fit  MATCHUP_DB GAMELOGS_DB OUT.json
    python3 rolex_minx.py eval MATCHUP_DB GAMELOGS_DB NEWS_DB MINX.json FIT.json OUT_DIR
"""
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nba_role as NR                                                         # noqa: E402
import nba_rolex as R                                                         # noqa: E402

BACK_SHARE, BACK_MIN_APPS = 0.8, 3          # a regular starter: 80%+ of his last 5 appearances, 3+ of them
K_ROLE = 3.0                                # starter / bench averages shrunk toward his last 10 with weight 3 games
LAMBDA = 30.0                               # ridge penalty (standardized features); fixed before the fit
FEATS = ("v3", "l1", "l3", "l5", "l10", "lS", "fs5", "bump", "ret", "ret_same", "st", "s5", "dst", "role",
         "role_d", "absem_st", "absem", "b2b", "rest3", "self_j1", "self_j2", "self_miss", "crowd", "dnp5")


def ewma(xs):
    return NR.ewma(xs) or 0.0


class Ctx:
    """Per team, its games in date order (R.Hist), with each game's raw absence bumps cached."""

    def __init__(self, rows, groups):
        self.h = R.Hist(rows)
        self.groups = groups
        self.pd = defaultdict(list)                     # team -> [(date, point diff)]
        self._bump = {}

    def set_scores(self, games):
        for _gid, d, home, away, hp, ap in games:
            if hp is None or ap is None:
                continue
            self.pd[home].append((d, hp - ap))
            self.pd[away].append((d, ap - hp))
        for v in self.pd.values():
            v.sort()

    def net(self, team, date):
        v = [x for d, x in self.pd.get(team, ()) if d < date]
        return sum(v) / len(v) if v else 0.0

    def bumps(self, team, date, active, absent):
        """v3's raw minutes bump per active player from `absent` (no WOWY, no 240 scale)."""
        prior = self.h.before(team, date)
        base, share = {}, {}
        for p in active:
            last = [b for _d, _g, b in prior if p in b and b[p]["min"] > 0][-NR.LAST_N:]
            base[p] = sum(b[p]["min"] for b in last) / len(last) if last else 0.0
            for x in absent:
                share[(p, x)] = sum(1 for b in last if x in b and b[x]["min"] > 0) / len(last) if last else 1.0
        out = defaultdict(float)
        for x in absent:
            mx = ewma([b[x]["min"] for _d, _g, b in prior if x in b and b[x]["min"] > 0])
            w = {p: base[p] * (NR.SAME_W if self.groups.get(p) and self.groups.get(p) == self.groups.get(x) else 1.0)
                 for p in active}
            tw = sum(w.values())
            for p in active:
                out[p] += (mx * w[p] / tw if tw else 0.0) * share[(p, x)]
        return out

    def game_bump(self, team, date, gid):
        """Hindsight bumps in a past game: who played, against the rotation players who did not."""
        k = (gid, team)
        if k not in self._bump:
            b = self.h.box[k]
            played = {p for p, r in b.items() if r["min"] > 0}
            absent = self.h.rotation(team, date) - played
            self._bump[k] = (self.bumps(team, date, played, absent) if absent else {}, absent)
        return self._bump[k]


def projected_starters(h, team, date, active):
    """The Pickz lineups-v2 rule: last game's five, players out removed, regular starters back (80%+ of their
    last 5 appearances, 3+) in for the newest starter, open spots filled by starts in the team's last 10."""
    prior = h.before(team, date)
    if not prior:
        return set()
    last = prior[-1][2]
    five = [p for p, r in last.items() if r["starter"] and p in active]
    streak = {}
    for p in five:
        n = 0
        for _d, _g, b in reversed(prior):
            if p in b and b[p]["starter"]:
                n += 1
            else:
                break
        streak[p] = n
    back = []
    for p in active:
        if p in five:
            continue
        apps = [b[p] for _d, _g, b in prior if p in b and b[p]["min"] > 0][-5:]
        if len(apps) >= BACK_MIN_APPS and sum(r["starter"] for r in apps) / len(apps) >= BACK_SHARE:
            back.append(p)
    for p in back:
        pool = [q for q in five if q not in back]
        if len(five) >= 5 and pool:
            five.remove(min(pool, key=lambda q: streak.get(q, 0)))
        if len(five) < 5:
            five.append(p)
    if len(five) < 5:
        starts = defaultdict(int)
        for _d, _g, b in prior[-10:]:
            for p, r in b.items():
                if r["starter"] and p in active:
                    starts[p] += 1
        for p in sorted(starts, key=lambda q: -starts[q]):
            if len(five) >= 5:
                break
            if p not in five:
                five.append(p)
    return set(five)


def features(cx, priors, team, opp, home, date, active, absent, starters):
    """{pid: {feature: value}} for the active players with 1+ earlier appearance for the team."""
    h = cx.h
    prior = h.before(team, date)
    v3 = NR.project(h.season, priors, cx.groups, team, date, set(active), set(absent), mode="v3")
    bump = cx.bumps(team, date, active, absent)
    em = (cx.net(team, date) - cx.net(opp, date)) / 2 + (1.5 if home else -1.5)
    rest = (dt.date.fromisoformat(date) - dt.date.fromisoformat(prior[-1][0])).days - 1 if prior else 3
    rot = h.rotation(team, date)
    l5 = {}
    for p in active:
        m = [b[p]["min"] for _d, _g, b in prior if p in b and b[p]["min"] > 0][-5:]
        l5[p] = sum(m) / len(m) if m else 0.0
    crowd = sum(l5[p] for p in active if p in rot)
    out = {}
    for p in active:
        games = [(d, g, b) for d, g, b in prior if p in b and b[p]["min"] > 0]
        if not games or p not in v3:
            continue
        mins = [b[p]["min"] for _d, _g, b in games]
        m = lambda n: sum(mins[-n:]) / len(mins[-n:])
        fs = []
        ret = ret_s = 0.0
        missing = defaultdict(int)
        for d, g, b in games[-5:]:
            bp, ab = cx.game_bump(team, d, g)
            fs.append(b[p]["min"] - bp.get(p, 0.0))
            for x in ab:
                missing[x] += 1
        n5 = len(games[-5:])
        for x, k in missing.items():
            if x in active and x != p:
                mx = ewma([b[x]["min"] for _d, _g, b in prior if x in b and b[x]["min"] > 0])
                ret += mx * k / n5
                if cx.groups.get(p) and cx.groups.get(p) == cx.groups.get(x):
                    ret_s += mx * k / n5
        sts = [b[p]["starter"] for _d, _g, b in games]
        sm = [b[p]["min"] for _d, _g, b in games if b[p]["starter"]]
        bm = [b[p]["min"] for _d, _g, b in games if not b[p]["starter"]]
        l10 = m(10)
        ms = (sum(sm) + K_ROLE * l10) / (len(sm) + K_ROLE)
        mb = (sum(bm) + K_ROLE * l10) / (len(bm) + K_ROLE)
        st = 1.0 if p in starters else 0.0
        s5 = sum(sts[-5:]) / len(sts[-5:])
        role = ms if st else mb
        rg = h.return_game(team, date, p)
        team5 = prior[-5:]
        dnp = sum(1 for _d, _g, b in team5 if not (p in b and b[p]["min"] > 0))
        out[p] = {"v3": v3[p]["min"], "l1": mins[-1], "l3": m(3), "l5": m(5), "l10": l10, "lS": m(len(mins)),
                  "fs5": sum(fs) / len(fs), "bump": bump.get(p, 0.0), "ret": ret, "ret_same": ret_s, "st": st,
                  "s5": s5, "dst": st - s5, "role": role, "role_d": (role - l10) * abs(st - s5),
                  "absem_st": abs(em) * st, "absem": abs(em), "b2b": 1.0 if rest == 0 else 0.0,
                  "rest3": 1.0 if rest >= 3 else 0.0, "self_j1": 1.0 if rg and rg[0] == 1 else 0.0,
                  "self_j2": 1.0 if rg and rg[0] >= 2 else 0.0, "self_miss": min(rg[1], 20) / 10 if rg else 0.0,
                  "crowd": (crowd - 240.0) / 10, "dnp5": dnp / 5}
    return out, v3


class Minx:
    def __init__(self, coefs):
        self.c = coefs

    def predict(self, f):
        c = self.c
        z = c["b0"] + sum(c["w"][k] * (f[k] - c["mu"][k]) / c["sd"][k] for k in FEATS)
        return min(NR.CAP + 4, max(0.0, z))


# ---------------------------------------------------------------- fit / eval (Mac, numpy)

def load_ctx(matchup_db, gamelogs_db, season):
    rows = R.load_box(matchup_db, season)
    prev = R.load_box(matchup_db, NR.PREV[season]) if season == "2026-27" else None
    groups = R.groups_of(prev or [])
    groups.update(R.groups_of(rows))
    if prev:
        priors = NR.Priors(prev, groups)
    else:
        pr = R.prior_rows(gamelogs_db, NR.PREV[season])
        for r in pr:
            groups.setdefault(r["pid"], None)
        priors = NR.Priors(pr, dict(groups))
    cx = Ctx(rows, groups)
    import sqlite3
    c = sqlite3.connect(f"file:{matchup_db}?{R.URI}", uri=True)
    games = c.execute("SELECT gid, date, home, away, home_pts, away_pts FROM games WHERE season = ? AND gid LIKE '002%' "
                      "ORDER BY date, gid", (season,)).fetchall()
    cx.set_scores(games)
    return cx, priors, games


def samples(cx, priors, games, reps=None, fitd=None):
    """Every (player-game) with 5+ earlier team games: features, the live projection's minutes, the actual.
    reps (point-in-time): actives and absents from the report at 23:00 UTC of the date (about 6 PM ET)."""
    h = cx.h
    out = []
    for gid, date, home, away, _hp, _ap in games:
        for team, opp in ((home, away), (away, home)):
            k = (gid, team)
            if k not in h.box or len(h.before(team, date)) < 5:
                continue
            b = h.box[k]
            played = {p for p, r in b.items() if r["min"] > 0}
            rot = h.rotation(team, date)
            if reps is None:
                active, absent = played, rot - played
            else:
                prior = h.before(team, date)
                recent = {p for _d, _g, bb in prior[-10:] for p, r in bb.items() if r["min"] > 0}
                rep = reps.at(date, team, f"{date}T23:00:00")
                outs = {p for p, s in rep.items() if s in ("Out", "Doubtful")}
                active, absent = (recent - outs) | (played - recent), rot & outs
            starters = projected_starters(h, team, date, active)
            f, _v3 = features(cx, priors, team, opp, team == home, date, active, absent, starters)
            live = None
            if fitd is not None:
                back = {}
                for x in rot:
                    rg = h.return_game(team, date, x)
                    if rg and x in active:
                        back[x] = rg
                act_starters = {p for p, r in b.items() if r["starter"]}
                adj = R.project_spots(h, priors, cx.groups, fitd, team, date, active, absent, back, act_starters, {})
                live = {p: v["min"] for p, (v, _w) in adj.items()}
            for p in played & set(f):
                ctx = bool(absent) or f[p]["ret"] > 0 or f[p]["dst"] != 0 or f[p]["self_j1"] or f[p]["self_j2"]
                out.append({"date": date, "gid": gid, "team": team, "pid": p, "y": b[p]["min"], "f": f[p],
                            "live": live.get(p) if live else None, "ctx": ctx, "start": b[p]["starter"]})
    return out


def fit_ridge(S, lam=LAMBDA):
    import numpy as np
    X = np.array([[s["f"][k] for k in FEATS] for s in S], float)
    y = np.array([s["y"] for s in S], float)
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    b0 = y.mean()
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(len(FEATS)), Z.T @ (y - b0))
    return {"feats": list(FEATS), "b0": float(b0), "lambda": lam,
            "mu": dict(zip(FEATS, map(float, mu))), "sd": dict(zip(FEATS, map(float, sd))),
            "w": dict(zip(FEATS, map(float, w)))}


def mae(xs):
    return sum(xs) / len(xs) if xs else None


def main():
    cmd = sys.argv[1]
    if cmd == "fit":
        matchup_db, gamelogs_db, out = sys.argv[2:5]
        cx, priors, games = load_ctx(matchup_db, gamelogs_db, "2025-26")
        S = samples(cx, priors, games)
        coefs = fit_ridge(S)
        M = Minx(coefs)
        coefs["train"] = {"n": len(S), "mae_minx": mae([abs(M.predict(s["f"]) - s["y"]) for s in S]),
                          "mae_v3": mae([abs(s["f"]["v3"] - s["y"]) for s in S]),
                          "mae_l5": mae([abs(s["f"]["l5"] - s["y"]) for s in S])}
        Path(out).write_text(json.dumps(coefs, indent=1))
        print(json.dumps(coefs["train"]), json.dumps({k: round(v, 2) for k, v in coefs["w"].items()}))
    elif cmd == "eval":
        matchup_db, gamelogs_db, news_db, minx_json, fit_json, out_dir = sys.argv[2:8]
        M = Minx(json.load(open(minx_json)))
        fitd = json.load(open(fit_json))
        cx, priors, games = load_ctx(matchup_db, gamelogs_db, "2026-27")
        res = {}
        for lab, reps in (("hindsight", None), ("point_in_time", R.Reports(news_db))):
            S = samples(cx, priors, games, reps=reps, fitd=fitd)
            S = [s for s in S if s["live"] is not None]
            dates = sorted({s["date"] for s in S})
            cut = [dates[len(dates) // 3], dates[2 * len(dates) // 3]]
            third = lambda d: 0 if d < cut[0] else 1 if d < cut[1] else 2
            r = {}
            for sub, keep in (("all", lambda s: True), ("context", lambda s: s["ctx"]),
                              ("no_context", lambda s: not s["ctx"]), ("starters", lambda s: s["start"]),
                              ("bench", lambda s: not s["start"]), ("third0", lambda s: third(s["date"]) == 0),
                              ("third1", lambda s: third(s["date"]) == 1), ("third2", lambda s: third(s["date"]) == 2)):
                ss = [s for s in S if keep(s)]
                a = mae([abs(M.predict(s["f"]) - s["y"]) for s in ss])
                b = mae([abs(s["live"] - s["y"]) for s in ss])
                r[sub] = {"n": len(ss), "minx": round(a, 3), "live": round(b, 3), "gain%": round(100 * (b - a) / b, 2),
                          "v3": round(mae([abs(s["f"]["v3"] - s["y"]) for s in ss]), 3)}
            res[lab] = r
            Path(out_dir).mkdir(parents=True, exist_ok=True)
            with open(Path(out_dir) / f"samples_{lab}.jsonl", "w") as fh:
                for s in S:
                    fh.write(json.dumps({**{k: s[k] for k in ("date", "gid", "team", "pid", "y", "live", "ctx", "start")},
                                         "minx": round(M.predict(s["f"]), 2), "f": {k: round(v, 3) for k, v in s["f"].items()}}) + "\n")
        m1 = res["hindsight"]["all"]["gain%"] >= 3 and all(res["hindsight"][f"third{i}"]["gain%"] > 0 for i in range(3))
        m2 = res["hindsight"]["context"]["gain%"] >= 5
        m3 = res["point_in_time"]["all"]["gain%"] > 0
        res["verdict"] = {"M1": m1, "M2": m2, "M3": m3, "pass": m1 and m2 and m3}
        Path(out_dir, "result.json").write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
