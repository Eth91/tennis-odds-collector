"""The Pickz NBA prop research feed (nba_research.py) and page (nba_research_ui.py): derived statistics, the payload
built from synthetic stores (books + alternate rungs, logs, official report vs news, absences, related props, live
and postponed games, stale books, engine flags), the page's JS against the Python, and the page's script syntax."""
import datetime as dt
import inspect
import json
import types
import math
import pathlib
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nba_matchup as MU
import nba_research as RS
import nba_research_ui as UI

NODE = shutil.which("node")
NOW = dt.datetime(2026, 10, 26, 23, 30, tzinfo=dt.timezone.utc)      # 5:30 PM MT, 7:30 PM ET on 10/26


def test_hit_summary_and_values():
    s = RS.hit_summary([10, 12, 12, 15, None, 9], 12)
    assert s == {"n": 5, "over": 1, "under": 2, "push": 2, "avg": 11.6, "med": 12.0}
    assert RS.hit_summary([], 10.5)["n"] == 0 and RS.hit_summary([None], 10.5)["avg"] is None
    lg = {"pts": 20, "reb": 5, "ast": 7, "fg3m": None}
    assert RS.stat_value(lg, "pra") == 32 and RS.stat_value(lg, "pts_ast") == 27 and RS.stat_value(lg, "threes") is None


def test_pearson_and_main_line():
    assert RS.pearson([1, 2, 3, None, 4], [2, 4, 6, 100, 8]) == pytest.approx(1.0)      # the None pair is dropped
    assert RS.pearson([1, 2], [1, 2]) is None and RS.pearson([1, 1, 1], [1, 2, 3]) is None
    assert RS.pearson([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    rungs = [[4.5, 1.04, None], [11.5, 1.77, 1.98], [12.5, 2.05, 1.75], [19.5, 7.0, None]]
    assert RS.main_line(rungs) == 11.5 and RS.main_line([[4.5, 1.04, None]]) is None


# ── a synthetic slate ─────────────────────────────────────────────────────────────────────────────────────
GD = "2026-10-26"
SCHED = [{"gid": "G1", "date_et": GD, "utc": "2026-10-27T00:00:00Z", "status": 2, "status_text": "Q3 4:12",
          "home": "PHX", "away": "SAC"},
         {"gid": "G2", "date_et": GD, "utc": "2026-10-27T02:00:00Z", "status": 1, "status_text": "PPD",
          "home": "LAL", "away": "DEN"},
         {"gid": "G3", "date_et": "2026-10-27", "utc": "2026-10-28T00:00:00Z", "status": 1, "status_text": "7:00 pm ET",
          "home": "BOS", "away": "NYK"},
         {"gid": "G9", "date_et": "2026-10-30", "utc": "2026-10-31T00:00:00Z", "status": 1, "status_text": "",
          "home": "MIA", "away": "ORL"}]          # outside today/tomorrow: not on the page


def stores(d):
    q = sqlite3.connect(d / "lines.sqlite")
    q.execute("CREATE TABLE board (book TEXT, collected_at TEXT, gid TEXT, tip_utc TEXT, event TEXT, home TEXT, away TEXT, "
              "pid INTEGER, player TEXT, stat TEXT, line REAL, side TEXT, odds REAL)")
    q.execute("CREATE TABLE quotes (seen_at TEXT, book TEXT, gid TEXT, tip_utc TEXT, pid INTEGER, player TEXT, stat TEXT, "
              "line REAL, side TEXT, odds REAL)")
    q.execute("CREATE TABLE game_lines (seen_at TEXT, book TEXT, gid TEXT, tip_utc TEXT, market TEXT, side TEXT, line REAL, "
              "odds REAL)")
    rows = [("fd", "2026-10-26T23:25:00", "G1", 1, "Devin Booker", "points", 24.5, "over", 1.87),
            ("fd", "2026-10-26T23:25:00", "G1", 1, "Devin Booker", "points", 24.5, "under", 1.95),
            ("fd", "2026-10-26T23:25:00", "G1", 1, "Devin Booker", "points", 29.5, "over", 3.2),       # alt, over only
            ("dk", "2026-10-26T22:50:00", "G1", 1, "Devin Booker", "points", 25.5, "over", 1.95),      # DK: other line
            ("dk", "2026-10-26T22:50:00", "G1", 1, "Devin Booker", "points", 25.5, "under", 1.87),
            ("fd", "2026-10-26T23:25:00", "G1", 1, "Devin Booker", "assists", 6.5, "over", 1.9),
            ("fd", "2026-10-26T23:25:00", "G1", 1, "Devin Booker", "assists", 6.5, "under", 1.9),
            ("fd", "2026-10-26T23:25:00", "G1", 2, "Grayson Allen", "points", 11.5, "over", 1.9),
            ("fd", "2026-10-26T23:25:00", "G1", 2, "Grayson Allen", "points", 11.5, "under", 1.9),
            ("fd", "2026-10-26T23:25:00", "G1", 7, "Mystery Man", "steals", 1.5, "over", 1.9),         # unsupported
            ("fd", "2026-10-26T23:25:00", "G9", 9, "Not Today", "points", 10.5, "over", 1.9)]
    q.executemany("INSERT INTO board VALUES (?,?,?,'', '', '', '', ?,?,?,?,?,?)",
                  [(b, at, g, p, n, s, ln, sd, o) for b, at, g, p, n, s, ln, sd, o in rows])
    for t, line, o in (("2026-10-26T15:00:00", 23.5, 1.9), ("2026-10-26T20:00:00", 24.5, 1.87)):
        for side, oo in (("over", o), ("under", 1.9)):
            q.execute("INSERT INTO quotes VALUES (?, 'fd', 'G1', '', 1, 'Devin Booker', 'points', ?, ?, ?)", (t, line, side, oo))
    for market, side, line in (("spread", "home", -5.5), ("spread", "away", 5.5), ("total", "over", 228.5)):
        q.execute("INSERT INTO game_lines VALUES ('2026-10-26T23:00:00', 'fd', 'G1', '', ?, ?, ?, 1.9)", (market, side, line))
    q.commit(); q.close()
    n = sqlite3.connect(d / "news.sqlite")
    n.execute("CREATE TABLE snapshots (mark TEXT, published_at TEXT, game_date TEXT, matchup TEXT, team TEXT, pid INTEGER, "
              "player TEXT, status TEXT, reason TEXT)")
    n.execute("CREATE TABLE news_items (source TEXT, item_id TEXT, detected_at TEXT, player TEXT, pid INTEGER, team TEXT, "
              "game_date TEXT, status TEXT, headline TEXT, body TEXT, provenance TEXT, seeded INTEGER)")
    old = ("2026-10-26T13:00", "2026-10-26T17:00:04+00:00")
    new = ("2026-10-26T17:30", "2026-10-26T21:30:04+00:00")
    n.executemany("INSERT INTO snapshots VALUES (?,?,?,?,?,?,?,?,?)", [
        (*old, GD, "SAC@PHX", "PHX", 2, "Grayson Allen", "Questionable", "Injury/Illness - Ankle"),
        (*new, GD, "SAC@PHX", "PHX", 3, "Jusuf Nurkic", "Out", "Injury/Illness - Knee 07:30 (ET)"),  # parser's time column     # Allen dropped off: cleared
        (*new, GD, "SAC@PHX", "PHX", 8, "Former Sun", "Out", "Rest")])                      # traded: SAC logs only
    n.execute("INSERT INTO news_items VALUES ('x','i1','2026-10-26T20:00:00+00:00','Devin Booker',1,'PHX',?, 'q',"
              "'Booker questionable (ankle)','','x:underdog',0)", (GD,))
    n.commit(); n.close()
    sh = sqlite3.connect(d / "shadow.sqlite")
    sh.execute("CREATE TABLE flags (flag_id TEXT, logged_at TEXT, game_date TEXT, gid TEXT, pid INTEGER, stat TEXT, tier TEXT, "
               "card INTEGER, card_why TEXT, line REAL, void_reason TEXT)")
    sh.execute("INSERT INTO flags VALUES ('f','2026-10-26T20:00:00',?, 'G1', 2, 'pts', 'wowy', 0, 'EDGE TOO BIG', 11.5, NULL)", (GD,))
    sh.commit(); sh.close()
    m = MU.connect(d / "matchup.sqlite")
    rnd = random.Random(3)
    PG = "INSERT INTO player_games (gid, team, pid, pos, starter, min, pts, reb, ast, fg3m, stl, blk, tov, fga, fg3a, fta) " \
         "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    day = dt.date(2026, 9, 1)
    for i in range(30):                                  # 30 PHX games this season; Nurkic sits in games 20-29
        gid, date = f"0022600{i:03d}", day.isoformat()
        day += dt.timedelta(days=1 + i % 3)              # rest 0, 1, 2 days in turn (0 = back-to-back)
        home = "PHX" if i % 2 else "UTA"                 # PHX wins the even games by 8, loses the odd ones by 5
        phx, uta = (110, 102) if i % 2 == 0 else (100, 105)
        m.execute("INSERT INTO games (gid, season, date, home, away, home_pts, away_pts) VALUES (?,?,?,?,?,?,?)",
                  (gid, "2026-27", date, home, "UTA" if home == "PHX" else "PHX", phx if home == "PHX" else uta,
                   uta if home == "PHX" else phx))
        for t in ("PHX", "UTA"):
            m.execute("INSERT INTO team_games VALUES (?,?,?,90,20,10,12)", (gid, t, "UTA" if t == "PHX" else "PHX"))
        b_pts = 20 + i % 10
        m.execute(PG, (gid, "PHX", 1, "SG", 1, 30 + i % 10, b_pts, 4, 6 + (i % 3), 3, 1, 0, 3, 15 + i % 10, 6 + i % 4, 4 + i % 5))
        m.execute(PG, (gid, "PHX", 2, "", 0, 26, 10 + rnd.randint(-3, 3), 3, 2, 2, 1, 0, 1, 9, 4, 2))
        if i < 20:
            m.execute(PG, (gid, "PHX", 3, "C", 1, 28, 12, 10, 3, 0, 1, 1, 2, 10, 0, 4))
            m.execute(PG, (gid, "SAC", 8, "PF", 1, 30, 15, 6, 2, 1, 1, 0, 1, 12, 3, 3))   # a SAC history: not PHX's absence
    m.commit(); m.close()
    (d / "index.json").write_text(json.dumps({"players": {"1": ["PHX", "Devin Booker", "G"], "2": ["PHX", "Grayson Allen", "G"],
                                                           "3": ["PHX", "Jusuf Nurkic", "C"], "8": ["PHX", "Former Sun", "F"]}}))


def live_box(gid):
    assert gid == "G1"                                   # only the live game is fetched (G2 is postponed)
    mk = lambda pid, pts, ast: {"personId": pid, "played": "1", "statistics": {"minutes": "PT24M30.00S", "points": pts,
                                "reboundsTotal": 2, "assists": ast, "threePointersMade": 1}}
    return {"gameStatus": 2, "gameStatusText": "Q3 4:12", "homeTeam": {"score": 70, "players": [mk(1, 18, 4), mk(2, 7, 1)]},
            "awayTeam": {"score": 66, "players": []}}


def built(now, sched=None, box_get=None, cup=None):
    d = pathlib.Path(tempfile.mkdtemp())
    stores(d)
    tr = sqlite3.connect(d / "tracking.sqlite")
    tr.execute("CREATE TABLE tracking (date TEXT, player_id INTEGER, potential_ast REAL, ast_trk REAL, passes REAL, "
               "secondary_ast REAL, ft_ast REAL, reb_chances REAL, oreb_chances REAL, dreb_chances REAL, reb_trk REAL)")
    tr.execute("INSERT INTO tracking (date, player_id, potential_ast, reb_chances) VALUES ('2026-09-01', 1, 14, 9)")
    tr.execute("INSERT INTO tracking (date, player_id, potential_ast, reb_chances) VALUES ('2026-09-02', 1, 11, NULL)")
    tr.commit(); tr.close()
    rl = sqlite3.connect(d / "role.sqlite")              # the engine's flags (nba_role.sqlite), as nba_role_open.py writes them
    rl.execute("CREATE TABLE ratio_signals (rule TEXT, gid TEXT, pid INTEGER, market TEXT, book TEXT, line REAL, price REAL, "
               "volume REAL, date TEXT, player TEXT, logged_at TEXT, pinged INTEGER, PRIMARY KEY (rule, gid, pid, market))")
    rl.execute("CREATE TABLE idea_signals (rule TEXT, gid TEXT, pid INTEGER, market TEXT, line REAL, price REAL, note TEXT, "
               "date TEXT, player TEXT, logged_at TEXT, pinged INTEGER, PRIMARY KEY (rule, gid, pid, market))")
    rl.execute("CREATE TABLE signals (gid TEXT, pid INTEGER, market TEXT, side TEXT, book TEXT, line REAL, price REAL, ev REAL, "
               "p REAL, mu REAL, out_pids TEXT, date TEXT, team TEXT, player TEXT, logged_at TEXT, pinged INTEGER, "
               "PRIMARY KEY (gid, pid, market, side))")
    rl.executemany("INSERT INTO ratio_signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [
        ("EARLY_SURGE", "G1", 1, "points", "fd", 24.5, 1.87, 18.0, GD, "Devin Booker", "2026-10-26T02:00:00", 1),
        ("RATIO_PA28", "G0", 1, "assists", "fd", 5.5, 1.9, 10.0, "2026-10-20", "Devin Booker", "2026-10-20T02:00:00", 1)])
    rl.executemany("INSERT INTO idea_signals VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
        ("UNDERML", "G1", 2, "points", 9.5, 1.9259, "under p 0.443 ev 0.073", GD, "Grayson Allen", "2026-10-26T23:30:00", 0),
        ("UNDER20", "G1", 2, "rebounds", 3.5, 1.8, "proj 2.1 min 19.8", GD, "Grayson Allen", "2026-10-26T23:30:01", 0),  # a failed send
        ("UNDER20", "G1", 1, "points", 24.5, 1.7, "proj 15.9 min 30.2", GD, "Devin Booker", "2026-10-26T23:30:00", 1),
        ("UNDER20", "G1", 1, "rebounds", 5.5, 1.7, "proj 3.9 min 30.2", GD, "Devin Booker", "2026-10-26T23:30:00", 0),   # 29% below
        ("UNDER20", "G1", 1, "assists", 6.5, 1.6, "proj 3.5 min 30.2", GD, "Devin Booker", "2026-10-26T23:30:00", 0),    # −167
        ("UNDER20", "G1", 1, "threes", 2.5, 1.9, "proj 1.5 min 30.2", GD, "Devin Booker", "2026-10-26T23:30:00", 0),     # threes
        ("RETURN_UNDER", "G1", 2, "assists", 3.5, 1.8, "proj 2.0 min 18.0", GD, "Grayson Allen", "2026-10-26T23:30:00", 1),  # another rule
        ("UNDER20", "G0", 1, "points", 24.5, 1.7, "proj 15.0 min 30.2", "2026-10-20", "Devin Booker", "2026-10-20T23:30:00", 1)])
    rl.execute("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               ("G1", 3, "rebounds", "under", "fd", 9.5, 2.0, 0.109, 0.55, 7.8, "[]", GD, "PHX", "Jusuf Nurkic", "2026-10-26T06:24:03", 1))
    rl.commit(); rl.close()
    return RS.build(now=now, sched=sched or SCHED, lines=d / "lines.sqlite", news=d / "news.sqlite", shadow=d / "shadow.sqlite",
                    matchup=d / "matchup.sqlite", index=d / "index.json", box_get=box_get or live_box, tracking=d / "tracking.sqlite",
                    role_db=d / "role.sqlite", cup=cup, gamelogs=d / "none.sqlite")


@pytest.fixture(scope="module")
def payload():
    return built(NOW)


def _corr_reference(props, logs):
    """correlations as first written (every pair both ways, five-pass Pearson): the fast one must match it exactly."""
    def pearson(xs, ys):
        pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
        if len(pairs) < 3:
            return None
        mx = sum(x for x, _ in pairs) / len(pairs)
        my = sum(y for _, y in pairs) / len(pairs)
        sxy = sum((x - mx) * (y - my) for x, y in pairs)
        sxx = sum((x - mx) ** 2 for x, _ in pairs)
        syy = sum((y - my) ** 2 for _, y in pairs)
        return None if sxx <= 0 or syy <= 0 else sxy / math.sqrt(sxx * syy)
    series = {p["id"]: {r[1]: (r[2], RS.stat_value(dict(zip(RS.LOG_COLS, r)), p["market"])) for r in logs.get(p["pid"], [])} for p in props}
    out = {}
    for p in props:
        mine, res = series[p["id"]], []
        for o in props:
            if o["gid"] != p["gid"] or o["id"] == p["id"] or (o["pid"] == p["pid"] and o["market"] == p["market"]):
                continue
            if o["pid"] != p["pid"] and o["team"] != p["team"]:
                continue
            theirs = series[o["id"]]
            shared = [g for g in mine.keys() & theirs.keys() if mine[g][0] == theirs[g][0] == p["team"]]
            if len(shared) < RS.CORR_MIN_N:
                continue
            r = pearson([mine[g][1] for g in shared], [theirs[g][1] for g in shared])
            if r is not None:
                res.append({"id": o["id"], "r": round(r, 2), "n": len(shared)})
        out[p["id"]] = sorted(res, key=lambda x: (-abs(x["r"]), x["id"]))[:RS.CORR_TOP]
    return out


def test_correlations_match_the_reference():
    # each pair computed once now (r is symmetric): the same lists as computing both ways, on random teams and logs,
    # a player's props on two teams (one unresolved) included
    for seed in range(4):
        rnd = random.Random(seed)
        props, logs = [], {}
        for g in range(4):
            for t in ("A", "B"):
                for pid in range(g * 100 + (0 if t == "A" else 50), g * 100 + (0 if t == "A" else 50) + 6):
                    logs[pid] = [[{"date": f"2026-0{1 + k % 9}-{10 + k % 18}", "gid": f"g{k}", "team": t if rnd.random() < 0.95 else "Z",
                                   "min": 30.0, "pts": rnd.randint(0, 40), "reb": rnd.randint(0, 15), "ast": rnd.randint(0, 12),
                                   "fg3m": rnd.randint(0, 6)}.get(c) for c in RS.LOG_COLS] for k in range(40 if pid % 3 else 12)
                                  if rnd.random() < 0.8]                       # some with few games: under the minimum
                    for m in rnd.sample(["points", "rebounds", "assists", "threes", "pra", "pts_reb"], 3):
                        props.append({"id": f"G{g}|{pid}|{m}", "gid": f"G{g}", "pid": pid, "market": m, "team": t if rnd.random() < 0.95 else None})
        assert RS.correlations(props, logs) == _corr_reference(props, logs)
    assert RS.pearson([1, 2, 3, None, 4], [2, 4, 6.5, 1, 8]) == pytest.approx(0.99586, abs=1e-5) and RS.pearson([1, 1, 1], [1, 2, 3]) is None


def test_flags_are_the_under_plays(payload):
    # only the under plays that ping: UNDER20 rows at −150 or better, not threes, our projection 30–50% below the line,
    # whether or not the send went through; another date's, the other rules', and UNDER20's other rows left out
    fl = payload["flags"]
    assert [(f["pid"], f["market"], f["line"], f["proj"]) for f in fl] == [(1, "points", 24.5, 15.9), (2, "rebounds", 3.5, 2.1)]
    assert all(f["side"] == "under" and f["date"] == GD for f in fl) and fl[0]["team"] == "PHX" and fl[0]["mins"] == 30.2
    assert fl[0]["price"] == 1.7 and fl[0]["at"] == "2026-10-26T23:30:00" and fl[1]["player"] == "Grayson Allen"


def test_under_flags_reader():
    assert RS.under_flags(None, [GD]) == [] and RS.under_flags(sqlite3.connect(":memory:"), []) == []
    assert RS.under_flags(sqlite3.connect(":memory:"), [GD]) == []          # no table yet
    U = RS.under_play
    assert U("points", 1 / 0.6, 10, 6.99) and U("points", 1.6667, 10, 5.0) and not U("points", 1.66, 10, 6)   # −150 or better
    assert not U("points", 1.9, 10, 7.0) and not U("points", 1.9, 10, 4.99) and not U("threes", 1.9, 2.5, 1.5)  # 30–50% below
    assert not U("points", 1.9, 0, 0) and not U("points", None, 10, 6) and not U("pra", 1.9, 30.5, None)
    # amendment 9: not when the line is 6-42% over his last-5 average, (lo, hi]; no ratio keeps the play
    lo, hi = RS.UNDER_L5
    assert U("points", 1.9, 10, 6, None) and U("points", 1.9, 10, 6, lo) and not U("points", 1.9, 10, 6, lo + 1e-9)
    assert not U("points", 1.9, 10, 6, 1.2) and not U("points", 1.9, 10, 6, hi) and U("points", 1.9, 10, 6, hi + 1e-9)
    assert U("points", 1.9, 10, 6, 0.8) and U("points", 1.9, 10, 6, 2.0)
    rc = sqlite3.connect(":memory:")
    rc.execute("CREATE TABLE idea_signals (rule TEXT, gid TEXT, pid INTEGER, market TEXT, line REAL, price REAL, note TEXT, "
               "date TEXT, player TEXT, logged_at TEXT, pinged INTEGER)")
    rc.execute("INSERT INTO idea_signals VALUES ('UNDER20','G1',1,'pra',30.5,1.8,'proj 18.0',?,'A','2026-10-26T23:30:00',0)", (GD,))
    rc.execute("INSERT INTO idea_signals VALUES ('UNDER20','G1',2,'pra',30.5,1.8,'no projection',?,'B','2026-10-26T23:30:00',1)", (GD,))
    rc.execute("INSERT INTO idea_signals VALUES ('UNDER20','G1',3,'pra',30.5,1.8,'proj 18.0 min 30.1 l5 1.234567',?,'C','2026-10-26T23:31:00',0)", (GD,))
    rc.execute("INSERT INTO idea_signals VALUES ('UNDER20','G1',4,'pra',30.5,1.8,'proj 18.0 min 30.1 l5 1.5',?,'D','2026-10-26T23:31:00',1)", (GD,))
    rc.execute("INSERT INTO idea_signals VALUES ('UNDER20','G1',5,'pra',30.5,1.8,'proj 18.0 min 30.1 l5 x',?,'E','2026-10-26T23:31:00',1)", (GD,))
    assert [(f["pid"], f["proj"], f["mins"]) for f in RS.under_flags(rc, [GD])] == [(1, 18.0, None), (4, 18.0, 30.1), (5, 18.0, 30.1)]


def test_slate_holds_until_6am_et():
    # 1:30 AM ET (11:30 PM MT): still Monday's slate, the late game and its props on it; 6:30 AM ET: Tuesday's
    late = built(NOW + dt.timedelta(hours=6))
    assert late["dates"][0] == GD and any(g["gid"] == "G1" for g in late["games"]) and late["props"]
    assert built(NOW + dt.timedelta(hours=11))["dates"][0] == "2026-10-27"


def test_payload_props_and_books(payload):
    ids = {p["id"] for p in payload["props"]}
    assert ids == {"G1|1|points", "G1|1|assists", "G1|2|points"}, ids          # no steals, no out-of-range game
    # the line history, compact: whole minutes since hist_t0, prices to 3 places (as ISO strings it was 2/3 of a prop)
    pts = [x for p in payload["props"] for h in p["hist"].values() for x in h]
    assert pts and payload["hist_t0"] and all(isinstance(x[0], int) and x[0] >= 0 for x in pts)
    assert all(x[k] is None or round(x[k], 3) == x[k] for x in pts for k in (2, 3))
    g1 = next(g for g in payload["games"] if g["gid"] == "G1")
    assert set(g1["spots"]) == {g1["home"], g1["away"]} and g1["spots"][g1["home"]]["rest"] is None   # each team's schedule spot
    b = next(p for p in payload["props"] if p["id"] == "G1|1|points")
    assert b["main"] == 24.5 and b["books"]["fd"]["main"] == 24.5 and b["books"]["dk"]["main"] == 25.5
    assert [29.5, 3.2, None] in b["books"]["fd"]["rungs"]                       # the over-only alt is kept, as such
    assert (b["team"], b["opp"], b["home"]) == ("PHX", "SAC", True)
    assert b["open"] == [23.5, 1.9, "2026-10-26T15:00:00"]
    lg = [dict(zip(RS.LOG_COLS, r)) for r in payload["players"]["1"]["logs"]]
    assert [l["rest"] for l in lg[:5]] == [None, 0, 1, 2, 0]                     # days off; none before his first game
    assert [l["margin"] for l in lg[:2]] == [8, -5] and lg[0]["fga"] == 15 and lg[0]["fta"] == 4
    # usage %: (15 FGA + .44 * 4 FTA + 3 TOV) of PHX's (90 + .44 * 20 + 12), over his 30 of the team's 84 minutes / 5
    assert lg[0]["usg"] == round(100 * (15 + .44 * 4 + 3) * (84 / 5) / (30 * (90 + .44 * 20 + 12)), 1) == 10.0
    assert RS.usage(0.5, 1, 0, 0, 90, 20, 12, 240) is None and RS.usage(30, 15, 4, 3, None, 20, 12, 240) is None
    # tracking: potential assists / rebound chances; a tracked game with no rebounding row is 0 chances; none untracked
    assert [(l["pot_ast"], l["reb_ch"]) for l in lg[:3]] == [(14, 9), (11, 0), (None, None)]
    s = b["summary"]["l10"]                                                    # last 10 PHX games: 20..29 pts
    assert s["n"] == 10 and s["over"] == 5 and s["under"] == 5
    assert payload["sources"]["books"]["dk"]["stale"] is True and payload["sources"]["books"]["fd"]["stale"] is False
    assert json.loads(json.dumps(payload, default=str))                       # serializable as written


def test_payload_games_live_and_postponed(payload):
    g = {x["gid"]: x for x in payload["games"]}
    assert set(g) == {"G1", "G2", "G3"} and g["G2"]["state"] == "postponed" and g["G3"]["state"] == "pregame"
    assert g["G1"]["state"] == "live" and g["G1"]["score"] == [66, 70] and g["G1"]["lines"]["total"] == 228.5
    b = next(p for p in payload["props"] if p["id"] == "G1|1|points")
    assert b["live"] == {"value": 18.0, "min": 24.5}


def test_payload_availability(payload):
    inj = payload["injuries"]
    assert inj[f"{GD}|2"]["official"] is None and inj[f"{GD}|2"]["listed_team"] is True    # dropped from the latest report
    assert inj[f"{GD}|1"]["news"][0]["source"] == "x @underdog" and inj[f"{GD}|1"]["official"] is None
    ab = payload["absences"][f"{GD}|PHX"]
    assert [a["pid"] for a in ab] == [3] and ab[0]["name"] == "Jusuf Nurkic" and len(ab[0]["played"]) == 20  # not the traded 8
    # the With / Without filter's data: PHX's games, and each player on its roster now who played for it, most minutes first
    mt = payload["mates"]["PHX"]
    assert len(mt["gids"]) == 30 and [m["pid"] for m in mt["mates"]] == [1, 3, 2]          # not 8: no PHX game
    nk = mt["mates"][1]
    assert nk["on"] == "1" * 20 + "0" * 10 and nk["since"] == mt["mates"][0]["since"] and nk["gp"] == 20 and nk["mpg"] == 28.0
    ir = payload["inj_report"][f"{GD}|PHX"]                # the Injuries view: the traded-in 8 has no PHX game to read
    assert ir["listed"] and [(e["pid"], e["missed"], e["starter"]) for e in ir["players"]] == [(8, 0, True), (3, 10, True)]
    assert ir["players"][1]["reason"] == "Injury/Illness - Knee" and not ir["players"][1]["fresh"]   # out the last 10


def test_payload_related_and_flags(payload):
    rel = payload["related"]["G1|1|points"]
    assert {r["id"] for r in rel} <= {"G1|1|assists", "G1|2|points"} and all(r["n"] >= 15 for r in rel)
    allen = next(p for p in payload["props"] if p["id"] == "G1|2|points")
    assert allen["flag"] == {"tier": "wowy", "card": 0, "why": "EDGE TOO BIG", "line": 11.5}
    assert allen["ctx"]["group"] is None or allen["ctx"]["group"] in RS.DVP_GROUPS
    b = next(p for p in payload["props"] if p["id"] == "G1|1|points")
    assert b["ctx"]["group"] == "SG" and b["ctx"]["opp_games"] == 0                 # SAC has no cached games
    assert b["ctx"]["def_rank"] is None and b["ctx"]["pace_rank"] is None           # no rank without opponent games
    assert b["ctx"]["pos"] == "SG" and allen["ctx"]["pos"] == "G"                    # his starts; else the index
    assert (b["ctx"]["pos_rank"], b["ctx"]["pos_n"]) == (1, 2) and allen["ctx"]["pos_rank"] == 2   # PPG among guards
    rt = payload["ranks"][GD]
    assert rt["teams"] == 2 and sorted(rt["def"].values()) == [1, 2] and set(rt["dvp"]) == set(RS.DVP_GROUPS)
    assert sorted(rt["dvp"]["G"]["points"].values()) == [1, 2]
    assert payload["ranks"]["2025-26"]["teams"] == 0                                  # no cached games last season


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_matches_python(payload):
    rnd = random.Random(11)
    cases = [[rnd.choice([None] + list(range(0, 40))) for _ in range(rnd.randint(0, 25))] for _ in range(40)]
    lines = [rnd.choice([0.5, 9.5, 12, 20.5, 25]) for _ in cases]
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    p = next(x for x in payload["props"] if x["id"] == "G1|1|points")
    logs = [dict(zip(RS.LOG_COLS, r)) for r in payload["players"]["1"]["logs"]]
    (d / "t.js").write_text("""
const C = require('./core.js'); const fs = require('fs');
const inp = JSON.parse(fs.readFileSync(process.argv[2]));
const out = {hits: inp.cases.map((v, i) => C.hitSummary(v, inp.lines[i]))};
out.vals = inp.logs.map(l => [C.statValue(l, 'pra'), C.statValue(l, 'threes')]);
out.win = ['l5','l10','l20','season','last','all'].map(w => C.windowed(inp.logs, w, '2026-27').length);
const wk = 'pp-pp--ppppppppp'.split('').map((c, i) => ({i: i, date: '2026-10-01', dnp: c === '-' ? 1 : 0}));     // 13 played, 3 missed
out.wdnp = ['l5','l10','l20'].map(w => { const x = C.windowed(wk, w, '2026-27'); return [x.length, x.filter(l => !l.dnp).length]; });
out.splits = C.splitRows(inp.logs, 'points', 24.5, {opp: 'UTA', without: [{name: 'N', played: inp.played, since: '2026-09-01', team: 'PHX'}]})
  .map(r => [r.label, r.s.n, r.s.over]);
const props = inp.props, g = {G1: {date: '2026-10-26'}, G2: {date: '2026-10-26'}};
const st = {date: '2026-10-26', gid: 'all', team: 'all', market: 'points', book: 'dk', q: '', lmin: '', lmax: '', omin: '', omax: ''};
out.f1 = C.filterProps(props, st, x => g[x], () => []).map(p => p.id);
out.f2 = C.filterProps(props, Object.assign({}, st, {market: 'all', book: 'all', q: 'allen'}), x => g[x], () => []).map(p => p.id);
out.f3 = C.filterProps(props, Object.assign({}, st, {market: 'all', book: 'all', lmin: '12', omax: '-110'}), x => g[x], () => []).map(p => p.id);
out.s1 = C.sortProps(props, 'line', 'asc', () => []).map(p => p.id);
out.s2 = C.sortProps(props, 'hit10', 'desc', () => []).map(p => p.id);
out.am = [C.american(1.87), C.american(2.5), C.american(null), Math.round(C.decimalOf(-150) * 1000)];
out.fl = [C.filterLogs(inp.logs, {home: true}).length, C.filterLogs(inp.logs, {home: false, starter: true}).length,
          C.filterLogs(inp.logs, {without: [{played: inp.played, since: '2026-09-01', team: 'PHX'}]}).length,
          C.filterLogs(inp.logs, {starter: false}).length];
const book = props.find(p => p.id === 'G1|1|points');
out.rates = C.propRates(book, inp.logs, 'under', '2026-27');
const logsOf = p => p.pid === 1 ? inp.logs : [];
out.su = C.sortProps(props, 'hit10', 'desc', logsOf, 'under', '2026-27').map(p => p.id);
out.bp = [C.bestPrice(book, 24.5, 'all', 'under'), C.bestPrice(book, 25.5, 'all', 'over'), C.bestPrice(book, 29.5, 'all', 'under')];
out.fr = [C.filterLogs(inp.logs, {ranges: {min: [35, 39]}}).length, C.filterLogs(inp.logs, {result: 'W'}).length,
          C.filterLogs(inp.logs, {rest: 'b2b'}).length, C.filterLogs(inp.logs, {rest: '2+'}).length,
          C.filterLogs(inp.logs, {ranges: {fga: [20, 24]}, result: 'L', home: true}).length,
          C.filterLogs(inp.logs, {ranges: {margin: [-5, -5]}}).length,
          C.filterLogs(inp.logs, {oppSets: [{'2026-27': ['UTA']}]}).length, C.filterLogs(inp.logs, {oppSets: [{'2025-26': ['UTA']}]}).length];
out.px = inp.props.map(p => [C.fairAt(p, p.main), C.valueAt(p, p.main, 'over'), C.valueAt(p, p.main, 'under')]);
const nk = {played: inp.played, since: '2026-09-01', team: 'PHX'};
out.fw = [C.filterLogs(inp.logs, {with: [nk]}).length, C.filterLogs(inp.logs, {with: [nk], without: [nk]}).length,
          C.filterLogs(inp.logs, {with: [Object.assign({}, nk, {team: 'SAC'})]}).length,
          C.filterLogs(inp.logs, {with: [nk], home: true}).length, C.filterLogs(inp.logs, {blow: 'b'}).length];
out.z = [C.zscore(7, 10, 0.5), C.zscore(0, 0, 0.5), C.zscore(3, 3, null)];
out.sv = C.sortProps(props, 'value', 'desc', () => [], 'over').map(p => p.id);
const dp = [{id: 'a', ctx: {dvp_rank: 3, teams: 30}}, {id: 'b', ctx: {dvp_rank: 28, teams: 30}}, {id: 'c', ctx: {}},
            {id: 'd', ctx: {dvp_rank: 15, teams: 30}}, {id: 'e'}];
out.fav = [C.filterLogs([{spr: -3.5}, {spr: 7}, {spr: 0}, {spr: null}], {fav: 'f'}).length,
           C.filterLogs([{spr: -3.5}, {spr: 7}, {spr: 0}, {spr: null}], {fav: 'd'}).length,
           C.filterLogs([{spr: -3.5}, {spr: 7}, {spr: 0}, {spr: null}], {fav: null}).length];
const wxl = [{gid: 'a'}, {gid: 'b'}, {gid: 'c'}, {gid: 'd'}], wx = {a: [18, 30, 40, 0, 0], b: [5, 9, 60, 0, 0], c: [null, null, null, 1, 0]};
out.wind = [C.filterLogs(wxl, {wind: 'w', wx: wx}).map(l => l.gid), C.filterLogs(wxl, {wind: 'c', wx: wx}).map(l => l.gid)];
out.dvp = [C.sortProps(dp, 'dvp', 'desc', () => [], 'over').map(p => p.id), C.sortProps(dp, 'dvp', 'desc', () => [], 'under').map(p => p.id),
           C.sortProps(dp, 'dvp', 'asc', () => [], 'over').map(p => p.id)];
out.lst = [[18, 20.5, true, true], [18, 20, true, true], [21, 20, true, true], [20, 20, true, false], [19, 20.5, true, false],
           [18, 20.5, false, true], [20, 20.5, false, true], [19, 20, false, true], [21, 20, false, true], [20, 20, false, false], [18, 20, false, false]]
          .map(a => C.liveStatus(a[0], a[1], a[2], a[3])[0]);
out.ls = [C.liveStage('live', 3, 1.5, true), C.liveStage('live', 1, 1.5, true), C.liveStage('final', 0, 1.5, true),
          C.liveStage('live', 20, 18.5, false), C.liveStage('live', 10, 18.5, false), C.liveStage('live', 20, 20, false)];
console.log(JSON.stringify(out));
""")
    inp = {"cases": cases, "lines": lines, "logs": logs, "props": payload["props"],
           "played": payload["absences"][f"{GD}|PHX"][0]["played"]}
    (d / "in.json").write_text(json.dumps(inp))
    out = json.loads(subprocess.run([NODE, str(d / "t.js"), str(d / "in.json")], capture_output=True, text=True,
                                    check=True, cwd=d).stdout)
    for js, v, ln in zip(out["hits"], cases, lines):
        py = RS.hit_summary(v, ln)
        assert {k: js[k] for k in ("n", "over", "under", "push")} == {k: py[k] for k in ("n", "over", "under", "push")}
        assert (js["avg"] is None and py["avg"] is None) or js["avg"] == pytest.approx(py["avg"], abs=0.006)
        assert js["med"] == py["med"]
    assert out["vals"] == [[RS.stat_value(l, "pra"), RS.stat_value(l, "threes")] for l in logs]
    # DvP sort: overs want the softest defence (highest rank) first, unders the toughest; no rank goes last
    assert out["fav"] == [1, 1, 4]                        # favored / underdog; a pick'em or no line is neither
    assert out["wind"] == [["a"], ["b", "c"]]               # windy; calm or indoors; no weather is neither
    assert out["dvp"] == [["b", "d", "a", "c", "e"], ["a", "d", "b", "c", "e"], ["a", "d", "b", "c", "e"]]
    assert out["win"] == [5, 10, 20, 30, 0, 30]
    assert out["wdnp"] == [[5, 5], [12, 10], [16, 13]]                      # last n games played; missed weeks between them stay
    sp = {r[0]: r[1:] for r in out["splits"]}
    assert sp["Home"][0] + sp["Away"][0] == 30 and sp["Started"][0] == 30 and sp["Bench"][0] == 0
    assert sp["Without N"][0] == 10                                            # Nurkic sat the last 10
    assert sp["vs UTA"][0] == 30
    assert out["f1"] == ["G1|1|points"]                                        # DK + points
    # over 20.5 / 20 at 18: 3 more either way; a whole line's final push; under 20.5 at 18: 2 can still come; at 20: none
    assert out["lst"] == ["NEEDS 3", "NEEDS 3", "HIT", "PUSH", "MISS", "2 ROOM", "NO ROOM", "NO ROOM", "BUST", "PUSH", "HIT"]
    assert out["ls"] == [1, 0, 2, 1, 0, 0]              # an under at a whole line mid-game is still in play               # Live: in play first, then settled in a game still on, then finals
    assert out["f2"] == ["G1|2|points"]                                        # search
    assert out["f3"] == ["G1|1|points"]                                        # line >= 12 and over price <= -110
    assert out["s1"] == ["G1|1|assists", "G1|2|points", "G1|1|points"]          # ascending line
    assert len(out["s2"]) == 3                                                 # no logs: all missing, stable order
    assert out["s2"] == [p["id"] for p in payload["props"]]
    assert out["am"] == ["-115", "+150", "—", 1667]
    homes = sum(1 for l in logs if l["home"] == 1)
    assert out["fl"] == [homes, 30 - homes, 10, 0]                              # home; away starters; without Nurkic; bench
    # with Nurkic: his 20; with and without him: none; with him on another team: none (the games must be that team's)
    assert out["fw"] == [20, 0, 0, sum(1 for l in logs[:20] if l["home"] == 1), 0]      # no blowout: won by 8, lost by 5
    vals = [RS.stat_value(l, "points") for l in logs]
    for w, sl in (("l5", vals[-5:]), ("l10", vals[-10:]), ("l20", vals[-20:]), ("season", vals)):
        py = RS.hit_summary(sl, 24.5)
        assert out["rates"][w]["n"] == py["n"] and out["rates"][w]["rate"] == pytest.approx(py["under"] / py["n"])
    assert out["rates"]["h2h"]["n"] == 0 and out["rates"]["h2h"]["rate"] is None       # never played SAC
    assert out["su"][0] == "G1|1|points" or out["su"][0] == "G1|1|assists"             # only pid 1 has logs
    assert set(out["su"][2:]) == {"G1|2|points"}                                       # no logs: last
    assert out["bp"][0] == {"book": "fd", "odds": 1.95} and out["bp"][1] == {"book": "dk", "odds": 1.95}
    assert out["bp"][2] is None                                                        # the over-only alt has no under
    for (fair, vo, vu), pr in zip(out["px"], payload["props"]):                      # fair price + value: JS = Python
        f, n = RS.fair_at(pr["books"], pr["main"])
        assert (fair["p"] is None and f is None) or (fair["p"] == pytest.approx(f) and fair["n"] == n)
        for js, side in ((vo, "over"), (vu, "under")):
            py = RS.value_at(pr["books"], pr["main"], side)
            assert (js is None and py is None) or (js["ev"] == pytest.approx(py["ev"]) and js["book"] == py["book"])
    assert out["z"][0] == pytest.approx(RS.zscore(7, 10, .5)) and out["z"][1] is None and out["z"][2] is None
    evs = {pr["id"]: (RS.value_at(pr["books"], pr["main"], "over") or {}).get("ev") for pr in payload["props"]}
    have = [i for i in out["sv"] if evs[i] is not None]
    assert have == sorted(have, key=lambda i: -evs[i]) and out["sv"][len(have):] == [i for i in out["sv"] if evs[i] is None]
    exp = [sum(1 for l in logs if 35 <= l["min"] <= 39), sum(1 for l in logs if (l["margin"] or 0) > 0),
           sum(1 for l in logs if l["rest"] == 0), sum(1 for l in logs if l["rest"] is not None and l["rest"] >= 2),
           sum(1 for l in logs if 20 <= l["fga"] <= 24 and (l["margin"] or 0) < 0 and l["home"] == 1),
           sum(1 for l in logs if l["margin"] == -5)]
    exp += [30, 0]                                                                  # all vs UTA this season; none last
    assert out["fr"] == exp and exp[1] == 15 and exp[5] == 15 and exp[2] == 10 and 0 < exp[4] < 15, (out["fr"], exp)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_page_scripts_parse():
    html = UI.page()
    d = pathlib.Path(tempfile.mkdtemp())
    for i, part in enumerate(html.split("<script>")[1:]):
        js = part.split("</script>")[0]
        (d / f"s{i}.js").write_text(js)
        r = subprocess.run([NODE, "--check", str(d / f"s{i}.js")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    assert "__" not in html.split("<style>")[0] and "__TEAM_ID__" not in html and "1610612756" in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_rebound_rings_both_views():
    html = UI.page()
    line = lambda pre: html[html.index(pre): html.index("\n", html.index(pre))]
    cut = lambda pre: html[html.index(pre): html.index("\n}\n", html.index(pre)) + 3]
    src = "\n".join([line("const esc = s =>"), line("const ord = n =>"), cut("function shFill(d)"), cut("const RD_C = r =>")])
    d = pathlib.Path(tempfile.mkdtemp())
    # three teams, 10 games each: their opponents' rebounds against them, [g, reb, oreb, contested, dist x4, shot x4, miss3]
    (d / "t.js").write_text(src + """
const T = {BOS: [10, 380, 90, 160, 100, 150, 60, 70, 0, 0, 0, 0, 120], NYK: [10, 360, 80, 108, 120, 150, 60, 30, 0, 0, 0, 0, 100],
           ATL: [10, 380, 70, 190, 80, 150, 100, 50, 0, 0, 0, 0, 110], NOP: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]};
const me = [5, 50, 10, 20, 20, 15, 10, 5, 10, 10, 10, 20, 15], avg = {dist: [.4, .3, .2, .1], shot: [], contested: .5, miss3: .25};
console.log(JSON.stringify({def: rebRings(T.BOS, avg, T, "BOS"), me: rebRings(me, avg, null, "BOS"),
  fills: [shFill(0), shFill((6 / (220 / 30) - 1) * 50), shFill((7 / 5 - 1) * 50)]}));
""")
    out = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    texts = lambda h, c: re.findall(f'class="{c}">([^<]+)<', h)
    fills = lambda h: re.findall(r'fill="([^"]+)" fill-rule', h)
    f0, f2, f3 = out["fills"]
    # the defense view: a game against them in each ring (10, 15, 6, 7), shaded against the league's a team-game
    # (10, 15, 7.33, 5; a team with no games left out), ranked 1st = the fewest (ties share the better rank)
    assert texts(out["def"], "rdv") == ["10.0", "15.0", "6.0", "7.0"] and fills(out["def"]) == [f0, f0, f2, f3]
    assert [x for x in texts(out["def"], "rds") if "ft" not in x] == ["2nd", "1st", "1st", "3rd"]
    assert "BOS's opponents grab them" in out["def"] and "10 games" in out["def"] and "Off missed threes" not in out["def"]
    assert "42%<small>league 41%</small>" in out["def"]                # contested: 160 of 380, the league 458 of 1120
    # his view: shares of his boards against the players with rebound lines, no ranks
    assert texts(out["me"], "rdv") == ["40%", "30%", "20%", "10%"] and fills(out["me"]) == [f0] * 4
    assert texts(out["me"], "rds") == ["0–3 ft", "3–6 ft", "6–10 ft", "10+ ft"] and "50 boards" in out["me"]
    assert "40%<small>avg 50%</small>" in out["me"] and "30%<small>avg 25%</small>" in out["me"]


def test_page_controls_work_on_iphone():
    html = UI.page()
    # every tap (and every 30 s, and a return to the app) checks the data file's Last-Modified with a bodiless HEAD, at
    # most every 8 s, and downloads it in the background only when the server wrote a new one; the same file again
    # (generated_at unchanged) is not redrawn
    assert 'document.addEventListener("click", freshen, true);' in html and "setInterval(freshen, 30000);" in html
    # the file each sport reads (the league button steps through them: nba_props.json / nfl_props.json / nhl_props.json)
    assert 'fetch(dataUrl() + "?t=" + Date.now(), {method: "HEAD", cache: "no-store"})' in html
    assert 'const dataUrl = sp => (sp || SPORT) + "_props.json";' in html and 'const SPORTS = ["nba", "nfl", "nhl"]' in html
    assert "return sp === SPORT && m && m !== LAST_MOD ? load() : null;" in html and 'LAST_MOD = r.headers.get("Last-Modified") || LAST_MOD;' in html
    assert "Date.now() - CHECK_AT < 8000" in html and "if (D) { CHECK_AT = 0; freshen(); }" in html
    assert "if (D && FRESH && !AUTO_DAY && j.generated_at === D.generated_at) { LOADED_AT = Date.now(); return true; }" in html
    # iOS Safari can't drag the thumb of a range input stacked under another, so the dual sliders are pointer-event widgets
    assert 'type="range"' not in html and "dualRange(" in html and "touch-action:pan-y" in html
    # a double tap doesn't zoom the page (taps on the stat chips, pills and bars come quickly); a pinch still does
    assert "*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;touch-action:manipulation}" in html
    assert "user-scalable" not in html and "maximum-scale" not in html
    # the Pickz P (docs/icon.svg; icon-small.svg for the 64 px tab icon), versioned so a phone fetches the new one
    assert '<link rel="icon" href="icon-64.png?v=2">' in html and '<link rel="apple-touch-icon" href="icon-180.png?v=2">' in html
    # the headers (list, player and Matchup pages, all through --st) start 10 px below each iPhone's status bar /
    # Dynamic Island: its own safe-area inset, plus a gap
    assert "--st:calc(env(safe-area-inset-top) + 10px);" in html and html.count("env(safe-area-inset-top)") == 1
    # chart bars show their game on tap (a <title> only appears on hover); the book prices switch Over / Under
    assert "data-ps=" in html
    # a tap on a bar opens that game's box score (docs/box/{gid}.json, nba_boxscore), his row and the prop's stats marked
    assert 'if (gb) boxSheet(gb.dataset.gid, gb.dataset.tm, p);' in html and 'data-gid="${esc(l.gid)}"' in html
    # a box already loaded: the sheet is a box sheet (its team switch positioned) before the switch's pill is measured
    assert 's => { s.dataset.kind = "box"; bind(s, b); }' in html
    assert 'getf(`${SPORT === "nfl" ? "nflbox" : SPORT === "nhl" ? "nhlbox" : "box"}/${encodeURIComponent(gid)}.json`)' in html and "barTip(" not in html and ".tip{" not in html
    # the gauge opens the Matchup page (a page of its own in the history), with the opponent's recent games vs a position
    # group from docs/vs/{TEAM}.json (nba_vs): 5 rows, More / Less to 10, a row opens that game's box score
    assert '$("#mub", pg).onclick = () => { if (p.opp) openMatchup(p); };' in html and "function matchupSheet(" not in html
    # any player's page, prop or not: "v|<pid>|<market>" from docs/player/{pid}.json (nba_players), every stat's tab, a line
    # he sets (his average to the half below), no books; search finds any player; box score and Injuries rows open one
    assert "getf(`player/${pid}.json`)" in html and 'getf("player/index.json")' in html and "function propFor(id)" in html
    assert "line: p.v ? vLine(p) :" in html and "const mkts = p.v ? TAB_ORDER :" in html and 'if (p.v) { $("#pproj").innerHTML = ""; $("#pbk").innerHTML = ""; }' in html
    assert 'String(gid).startsWith("none:")' in html and "if (ST.view === \"props\" && q.length >= 2) searchPlayers(q);" in html
    assert '<tr data-vp="${r[0]}"' in html and 'data-vp="${e.pid}"' in html and "openPlayer(+v.dataset.vp)" in html
    assert 'getf(`${SPORT === "nfl" ? "nflvs" : "vs"}/${encodeURIComponent(p.opp || "")}.json`)' in html and 'if (MUP) h.set("mu", "1");' in html
    assert 'if (MUP && !h.get("mu")) closeMatchup(swiped);' in html and "rows = all.slice(0, MUP.more ? 10 : 5)" in html
    assert 'boxSheet(t.dataset.g, t.dataset.t, {market: mk, pid: +t.dataset.pid})' in html and '<div id="mp" class="pg"' in html
    # the box score rises once, full height, with the box in it: fetched on touch-down and kept, the bars on screen
    # fetched while idle; if it is not here in 140 ms a same-shape skeleton rises and the box fades in over it
    assert "const BOXC = new Map();" in html and "cw.onpointerdown" in html and "boxWarm(win);" in html
    assert '.sheet[data-kind="box"]{height:86vh}' in html and "setTimeout(r, 140, null)" in html and 'class="bxsk"' in html
    assert "Loading…</div>', () => {});\n  const s = $(\"#sheet\"), n = SHEET_N;\n  s.dataset.kind = \"box\"" not in html
    # the Matchup page's shot chart (docs/shots/{season}.json, nba_shots): six zones shaded against the league, the
    # player or the opponent's defense, this season once the opponent has 10 games, and where it gets scored on
    assert '<div class="shc" id="shc"></div>' in html and "getf(`shots/${encodeURIComponent(season)}.json`)" in html
    assert "MUP.shSeason = t && t.gp >= 10 ? D.season : prevSeason(D.season);" in html and "Where ${esc(p.opp)} gets scored on" in html
    assert "opp[k][0] * SH_PTS[k] / t.gp - j.league[k][0] * SH_PTS[k] / games" in html and "SH_PATH.length" not in html
    # the shot dots (docs/shots/p/{pid}.json): every shot on a to-scale court (the corner line 22 ft out, so a dot lands
    # in its zone), made green over missed red rings, Shots by default for the player, Zones as before; defense: zones
    assert "const SH_R3 = 237.5, SH_CX = 220," in html and "getf(`shots/p/${pid}.json`)" in html
    assert 'shView: "m", shSeason: null, shMode: "shots"' in html and 'const dotsOn = view === "player" && MUP.shMode !== "zones";' in html
    # Trending and Line moved are filters (the old Trends / Movers tabs land on them), with a Trend card on the player page; Lineups beside Injuries (NEW starters, the usual
    # five not starting), who guards him on the Matchup page (docs/matchups/{pid}.json, nba_defmatch)
    assert 'trends: "Trends"' not in html and 'movers: "Movers"' not in html and "list = onlyShow(list, ST);" in html
    assert 'if (ST.market === "trends") Object.assign(ST, {market: ORDER[0], trend: "1"});' in html and 'if (ST.market === "movers") Object.assign(ST, {market: ORDER[0], moved: "1"});' in html
    assert "data-only=" in html and "function trendCard(p)" in html and "${trendCard(p)}" in html
    # the matchup in words on a Tough - Good scale, no letter grade; Stale last on the rail; the filter sheet has no form selects
    assert "function muScale(gr)" in html and html.count("${muScale(gr)}") == 3 and html.count("${muWheel(gr)}") == 1 and "function muRow(" not in html and '"Grade "' not in html and "function gauge(" not in html
    assert '"double_double", "stale"];' in html and '["live"].concat(NFL_ORDER, "stale")' in html
    assert "f-team" not in html and "data-ft=" in html and "data-fb=" in html
    # the Matchup page: the parts in boxes, the positions on a rail, the last ten summed up
    assert html.count('${muRank(`DvP') == 3 and html.count("${muRail()}") == 3 and html.count("  muRailOn(mp);") == 3
    assert 'dd("grp"' not in html and "Went over their line" in html
    # no badges and no VALUE on a prop's row (the user, 2026-12-24)
    row = html[html.index("function row(p) {"):html.index("function banners()")]
    assert 'class="tg' not in row and "injTag" not in row and "VALUE" not in row and "<i>ODDS</i>" in row
    assert '["value", "Value"]' not in html and "<i>VALUE</i>" not in html
    assert '(ST.iv === "lu" ? (SPORT === "nfl" ? depthView() : SPORT === "nhl" ? nhlLinesView() : lineupsView()) : ST.iv === "ro" ?' in html and "function luTeam(t, e, key)" in html and 'isNew(pid) ? " · NEW" : ""' in html
    # role changes (docs/player/roles.json), the Live tab (props under way from their closing boards: only there), game script
    assert 'getf("player/roles.json")' in html and "function rolesView(" in html and 'data-iv="ro"' in html
    assert 'const ALL_TABS = ["live", "stale"];' in html and "list = list.filter(p => !p.closed);" in html
    # the flags (D.flags: the under plays that ping) are a line on the prop's page, SHADOW · NOT A
    # BET; Big Games, which had their place in the bottom bar, is archived (archive/big_games, 2026-12-28): a saved Flags,
    # Big Games or Markets view opens Props. WOWY (nba_onoff's on/off splits) sits between Props and Injuries
    assert 'let VIEWS = [["props", "Props"], ["wowy", "WOWY"], ["injuries", "Injuries"]];' in html and "mrow" not in html
    assert 'if (["props", "wowy", "injuries"].indexOf(ST.view) < 0) ST.view = "props";' in html and '"markets"' not in html
    assert '"Big Games"' not in html and "bigRender" not in html and "D.big" not in html
    assert 'getf(`${SPORT === "nhl" ? "nhlonoff" : "onoff"}/${t}.json?t=${Date.now()}`' in html
    # the With / Without sheet's shortcut: each teammate's On/off link opens WOWY on his team with that teammate off the
    # court and the prop's stat, the prop's player marked; only where the sport has the WOWY view
    assert '>${cnt}</small>${VIEWS.some(v => v[0] === "wowy") ? `<button class="lk wyk" data-wy="${m.key}">On/off ›</button>` : ""}' in html
    assert ".mrn .wyk{display:block;" in html, "its own line: the stats line's ellipsis would hide it on a phone"
    assert '$$("[data-wy]", s).forEach(b => b.onclick = () => toWowy(PX.p, +b.dataset.wy));' in html
    assert 'Object.assign(ST, {wt: p.team, wo: String(off), q: ""}, wowyStats().some(x => x[0] === p.market) ? {ws: p.market} : {});' in html
    # the NHL's WOWY: a skater's stat lists the skaters, saves the goalies; ice time a game is TOI
    assert '(!hk || gk(p) === (ws === "saves"))' in html and '(hk ? " TOI" : " mpg")' in html
    assert 'SPORT === "nhl" && r.pos === "G" ? `Started ${r.starts[0]} of the last ${r.starts[3]}, ${r.starts[1]} of ${r.starts[2]} before`' in html
    assert '${r.p === WOWY_ME ? " wme" : ""}' in html and 'ST.view = "wowy"; render(); window.scrollTo(0, 0);' in html
    assert 'ST.view === "flags"' not in html and "flagsView" not in html and 'flags: "Flags"' not in html
    assert 'if (ml) ml.style.display = ST.view === "props" ? "" : "none";' in html and 'if (ST.view === "props" && q.length >= 2)' in html
    assert "flagChips" not in html and "${flagsOf(p.id).length ? `<div" in html
    assert html.count("SHADOW · NOT A BET") == 2 and '<h3>Flags</h3><div class="box0"><span class="tg tf" style="margin:0 0 4px">SHADOW · NOT A BET</span>' in html
    assert "function liveRow(p)" in html and 'st = liveStatus(x.v, x.line, over, live)' in html
    assert 'if (f.blow === "b" && !(Math.abs(l.margin) >= 15)) return false;' in html and 'tchip("blow", "b", "Blowouts")' in html
    assert "function gameScript(p, g, logs, line, side)" in html and '<span class="gsp">' in html
    # schedule spots: a card on the player page, the back-to-back team in orange on its game card
    assert "function schedCard(p, g, logs, line, side)" in html and '$("#psc").innerHTML = schedCard(' in html and "function cardNote(g)" in html
    # referees: docs/refs.json (nba_refs) on the Matchup page and one line in the game script; officials under 10 games left out of the crew's mean
    assert 'getf("refs.json?t="' in html and '<div class="shc wg" id="rfc"></div>' in html and "refCard();" in html and "refsRow(p, g);" in html
    assert "d: r && r[1] >= 10 ?" in html
    # the combo checker: kept on the phone, opened from the floating button, the math in the shared core
    assert 'localStorage.getItem(LS("pickz_combo"))' in html and "comboStats(L, CMB_W, D.season)" in html and 'id="cmb"' in html and "comboPill();" in html
    assert "getf(`matchups/${pid}.json`)" in html and '<div class="shc wg" id="wgd"></div>' in html and "guardCard();" in html
    # the floating header fades what scrolls under it (no text under its title)
    assert '.ph::before{content:"";position:absolute;' in html
    # every sheet in the player page's look: near-black with a thin edge, capsule toggles, outline chips and buttons,
    # the main action white, the chart filters' capsule slider; no iOS grey sheet, blue button or blue slider
    import re
    assert "background:#0c0c0c" in html and ".btn.pri{border-color:#fff;background:#fff;color:#000}" in html
    assert re.search(r"\.seg\{[^}]*border:1px solid #2a2a2a;border-radius:21\.2px", html) and ".seg button[aria-pressed=\"true\"]{background:#313131}" in html
    assert 'class="dual"' not in html and "background:var(--blue)" not in html and "background:#1c1c1e" not in html
    # the reference layout: game cards, a floating Props / Markets / Injuries bar, a books table
    assert all(k in html for k in ('class="gc"', 'data-view="', '["injuries", "Injuries"]', 'id="pbk"'))
    # the Watchlist is a filter now (an old #view=watch link lands on it); a teammate named in an injury read opens his prop
    assert '["watch", "Watchlist"]' not in html and 'Object.assign(ST, {view: "props", watch: "1"})' in html and '["watch", ICON.star + "Watchlist"]' in html
    assert ".ijb[data-id]" in html and "function injView(" in html and 'ST.view === "injuries"' in html
    # the prop page's With / Without: any teammate, several at once, from the chip's sheet or the full filter sheet
    assert "function mateSheet(" in html and "data-mk2=" in html and "with: ms.filter(m => x.with[m.key]), without: ms.filter(m => x.without[m.key])" in html
    assert html.count("bindMates(s, dr, upd);") == 2
    # chart filters in scrolling rows, nothing behind a More toggle; the row keeps its place when a chip re-renders it
    assert ".fcs{display:flex;flex-wrap:nowrap" in html and 'id="more"' not in html and 'afterWrites(() => fx.forEach((x, i) => { x.scrollLeft = fl[i] || 0; }));' in html
    # three rows: the adjustable filters, the on / off ones, then With / Without and the W/O chips, before any open slider
    assert """${rchips.length ? `<div class="fcs">${rchips.join("")}</div>` : ""}<div class="fcs${rchips.length ? " fcw" : ""}">${chips.join("")}</div>${mchips.length ? `<div class="fcs fcw">${mchips.join("")}</div>` : ""}${panels}""" in html
    assert """if (ms.length) mchips.push(chip('id="mts\"""" in html and html.count("""chip('id="mts\"""") == 1
    assert html.index("if (ms.length) mchips.push(") < html.index("outs.forEach(m => mchips.push(")
    # a W/O chip by itself for every starter or 20+ minute player out tonight (NFL: 40%+ of the snaps)
    assert "function keyOut(p, g, ms, without, logs)" in html and 'big = SPORT === "nfl" ? 40 : SPORT === "nhl" ? 14 : 20;' in html and "(e.starter || e.mpg >= big)" in html
    # DvP and pace are ranges of the opponent's rank, this season's and last season's each by its own table
    assert 'data-t="dvp"' not in html and "t[o] >= r[0] && t[o] <= r[1]" in html and "s[D.season] = within(R.cur); s[prevS] = within(R.prev);" in html
    # another stat of the same player keeps his filters and window (only the line resets); a range his new stat has no
    # use for (potential assists on points) stays set but neither filters nor draws until he is back on assists
    assert "const same = was && who(CUR) === who(id);" in html and "fresh: null}, same ? {} : {" in html
    assert "if (!isRk(k) && forMarket(k, p.market)) ranges[k] = x.ranges[k];" in html and "ranges: ranges, oppSets: oppSets" in html
    assert "const ovOn = k => forMarket(k, p.market) && !!(DT.open[k] || DT.ranges[k]);" in html
    # the Injuries view is one list, most relevant first (minutes x the chance he sits); no Injuries tab among the Props tabs
    assert "injList().sort" not in html and "return out.sort((a, b) => injImpact(b) - injImpact(a));" in html
    # a Starter chip after the adjustable filters; a prop opens on this season's window; hit-rate boxes show a percentage
    assert html.index('rangeOrder().forEach(') < html.index('tchip("starter", true, "Starter")') < html.index("if (c.def_rank) chips.push(")
    assert 'win: windowed(logsOf(p), "season", D.season).length ? "season" : "l10"' in html
    assert 'if (x.n < 5) return {t: pct(x.rate), c: "sm"};' in html and 'h + "/" + x.n' not in html
    assert "ALL_TABS = [" in html and 'injury: "Injuries"' not in html and '"injury"' not in html
    # motion runs as Web Animations with a timer fallback, and nothing is fetched from a font CDN
    assert ".animate([" in html and "setTimeout(done" in html and "fonts.googleapis" not in html
    # every range chip but Margin draws its stat on the chart as white outline boxes (Margin can be negative: filter only)
    assert ('let OVL = {min: "min", fga: "FGA", fg3a: "3PTA", fta: "FTA", usg: "usage %", pot_ast: "potential assists", '
            'reb_ch: "rebound chances"}') in html and "l[ov]" in html
    # the adjustable filters come first; potential assists / rebound chances only on the props they bear on
    assert '["min", "fga", "usg", "reb_ch", "pot_ast", "fg3a"])\n  .concat(["pace", "dvp"], SPORT === "nba" ? ["fta"] : [], ["margin"], SPORT === "nfl" ? ["spr", "tot"] : []);' in html
    assert html.index("rangeOrder().forEach(k => isRk(k) ? kchip(k) : rchip(k));") < html.index("if (c.def_rank) chips.push(")
    assert 'pot_ast: ["assists", "pra", "pts_ast", "reb_ast"], reb_ch: ["rebounds", "pra", "pts_reb", "reb_ast"]' in html
    # no explanatory prose: notes are status only, empty states are titles only
    import re
    notes = re.findall(r'class="note"[^>]*>([^<$]*)', html)
    assert all(n.strip() in ("Loading…", "") or n.startswith("Couldn") for n in notes), notes
    assert not re.search(r'<div class="empty"><b>[^<]+</b>[A-Za-z]', html)
    # research+: fair price, honest hit-rate boxes, Trends + Injuries tabs, line history, books that disagree
    assert all(k in html for k in ("fairAt(", "hbox(", "histChart("))
    # 6-7: the alt-line ladder (one-sided rungs colored against their own implied chance) and the scorecard sheet
    assert all(k in html for k in ("function ladder(", "chanceSide(", "data-ll=", "_research_score.json", "scoreSheet"))
    # 6: the alt-line ladder (tap a rung to use it); 7: the scorecard sheet reads the nightly replay's JSON
    assert "function ladder(" in html and "data-ll=" in html and "SPORT + \"_research_score.json?t=\"" in html and "function scoreSheet(" in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_page_never_hides_the_projection_record():
    html = UI.page()
    # the user's rule: never conceal that the model lost to FanDuel's close or that the blend added nothing; not-a-bet stays
    assert "MODEL ESTIMATE · NOT A BET" in html and 'vs FanDuel close</span><b class="dn">Lost</b>' in html and 'Blend with the price</span><b>Added nothing</b>' in html
    assert "TUNING · IN-SAMPLE" in html and "(p.label ?" in html and "Pre-registered verdicts" in html
    assert html.count('NOT A BET</span></h2>') == 4 and "NONE · RESEARCH ONLY" in html
    # the verdict rows split the pre-registered sentences into claim / YES-NO / reason
    rx = r'/^(.*):\s*(YES|NO)\b\s*(.*?)\.?$/'
    assert rx in html
    vs = ["M1 projects stats better than B2 (CRPS, A and B): YES.",
          "M1 is calibrated (FanDuel-line reliability within 3 pts and PIT deciles 10-12% on A): NO (reliability fails, PIT fails).",
          "M1 beats FanDuel's close (model - close log loss, A and C): NO."]
    js = f"const r = {rx}; console.log(JSON.stringify(process.argv.slice(1).map(v => (m => m && [m[1], m[2], m[3]])(r.exec(v)))))"
    out = json.loads(subprocess.run([NODE, "-e", js, *vs], capture_output=True, text=True, check=True).stdout)
    assert out == [["M1 projects stats better than B2 (CRPS, A and B)", "YES", ""],
                   ["M1 is calibrated (FanDuel-line reliability within 3 pts and PIT deciles 10-12% on A)", "NO", "(reliability fails, PIT fails)"],
                   ["M1 beats FanDuel's close (model - close log loss, A and C)", "NO", ""]], out


def test_board_links_the_page():
    import nba_board as B
    assert 'href="nba_props.html"' in B.html({"record": None, "slates": [], "retracted": [], "offcard": []})


def test_write_is_atomic(payload):
    d = pathlib.Path(tempfile.mkdtemp())
    RS.write(d, payload)
    assert json.loads((d / "nba_props.json").read_text())["props"] and (d / "nba_props.html").read_text().startswith("<!doctype")
    assert not list(d.glob(".*.tmp"))
    # the page's worker beside it, the same version as the page (a launch opens from the phone's copy)
    b = UI.build_id()
    assert f'BUILD = "{b}"' in (d / "nba_props.html").read_text() and f'const BUILD = "{b}"' in (d / "pickz-sw.js").read_text()


def test_page_launches_from_the_phones_copy():
    html, b = UI.page(), UI.build_id()
    # one version a code change: the page and its worker carry it, and it moves with any part of the page's code
    assert html.count(f'BUILD = "{b}"') == 1 and "__BUILD__" not in html and "__BUILD__" not in UI.sw() and len(b) == 12
    UI.CSS, css = UI.CSS + " ", UI.CSS
    try:
        assert UI.build_id() != b
    finally:
        UI.CSS = css
    # registered for the page alone; a new version loads only when the page goes to the background, not under a finger,
    # and never on the first install (no worker had the page before it)
    assert 'navigator.serviceWorker.register("pickz-sw.js", {scope: "./nba_props.html"})' in html
    assert 'addEventListener("controllerchange", () => { if (had) SW_NEW = true; });' in html
    assert "if (document.hidden && SW_NEW) { location.reload(); return; }" in html and "r && r.update()" in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_service_worker_serves_only_the_page():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "t.js").write_text("""const H = {}, store = {}, deleted = [];
const self = {registration: {scope: "https://x.test/nba_props.html"}, addEventListener: (k, f) => { H[k] = f; },
  skipWaiting: () => Promise.resolve(), clients: {claim: () => Promise.resolve()}};
let PAGE_TEXT = "";
const fetch = (u, o) => Promise.resolve({ok: true, status: 200, url: String(u.url || u), clone() { return {text: () => Promise.resolve(PAGE_TEXT)}; }, net: true});
const caches = {open: k => Promise.resolve({put: (u, r) => { store[k] = r; return Promise.resolve(); }, match: u => Promise.resolve(store[k] || undefined)}),
  keys: () => Promise.resolve(Object.keys(store).concat(["pickz-data", "pickz-shell-old"])), delete: k => { deleted.push(k); return Promise.resolve(true); }};
""" + UI.sw().replace(UI.build_id(), "b1") + """
const ev = r => { const e = {request: r, waitUntil(p) { this.p = p; }, respondWith(p) { this.res = p; }}; return e; };
(async () => {
  const out = {};
  PAGE_TEXT = 'const CACHE = "pickz-data", BUILD = "b0";';                     // the page isn't this version yet
  let e = ev(); H.install(e); out.stale = await e.p.then(() => "installed", () => "refused");
  PAGE_TEXT = 'const CACHE = "pickz-data", BUILD = "b1";';
  e = ev(); H.install(e); out.fresh = await e.p.then(() => "installed", () => "refused");
  e = ev(); H.activate(e); await e.p; out.deleted = deleted;
  out.cached = !!store["pickz-shell-b1"]; store["pickz-shell-b1"] = {copy: true};
  const nav = ev({mode: "navigate", url: "https://x.test/nba_props.html?t=1"}); H.fetch(nav);
  out.nav = nav.res ? (await nav.res).copy ? "copy" : "network" : "untouched";
  for (const [k, r] of [["data", {mode: "cors", url: "https://x.test/nba_props.json"}], ["other page", {mode: "navigate", url: "https://x.test/index.html"}]]) {
    const x = ev(r); H.fetch(x); out[k] = x.res ? "intercepted" : "untouched"; }
  console.log(JSON.stringify(out));
})();
""")
    out = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    # a worker caches its own version of the page or none; old copies go, the data's cache stays
    assert out["stale"] == "refused" and out["fresh"] == "installed" and out["deleted"] == ["pickz-shell-old"]
    # the page opens from the copy; the data files and the other pages are left to the network
    assert out["cached"] and out["nav"] == "copy" and out["data"] == "untouched" and out["other page"] == "untouched"


# ── prices, the change log, blended ranks, fresh absences (research+ 2026-10-26) ──────────────────────────────
def test_replay_carries_the_board_forward():
    # quotes is a CHANGE log: t2 writes only the over that moved, t3 pulls the 20.5 rung (odds NULL)
    rows = [("t1", "fd", "G", 7, "points", 20.5, "over", 1.9), ("t1", "fd", "G", 7, "points", 20.5, "under", 1.9),
            ("t1", "fd", "G", 7, "points", 21.5, "over", 2.2), ("t1", "fd", "G", 7, "points", 21.5, "under", 1.65),
            ("t2", "fd", "G", 7, "points", 20.5, "over", 2.05),
            ("t3", "fd", "G", 7, "points", 20.5, "over", None), ("t3", "fd", "G", 7, "points", 20.5, "under", None)]
    mains = [(t, RS.main_of(st[("G", 7, "points", "fd")])) for t, st in RS.replay(iter(rows))]
    assert mains == [("t1", (20.5, 1.9, 1.9)), ("t2", (20.5, 2.05, 1.9)), ("t3", (21.5, 2.2, 1.65))]
    d = pathlib.Path(tempfile.mkdtemp())
    q = sqlite3.connect(d / "l.sqlite")
    q.execute("CREATE TABLE quotes (seen_at TEXT, book TEXT, gid TEXT, tip_utc TEXT, pid INTEGER, player TEXT, stat TEXT, "
              "line REAL, side TEXT, odds REAL)")
    q.executemany("INSERT INTO quotes VALUES (?,?,?,'',?,'',?,?,?,?)", [(t.replace("t", "2026-10-26T0") + ":00:00", *r)
                                                                        for t, *r in rows])
    h = RS.line_history(q, ["G"])[("G", 7, "points")]["fd"]
    assert [x[1:] for x in h] == [[20.5, 1.9, 1.9], [20.5, 2.05, 1.9], [21.5, 2.2, 1.65]]


def test_fair_value_and_z():
    books = {"fd": {"rungs": [[20.5, 1.9, 1.9], [24.5, 3.0, None]]}, "dk": {"rungs": [[20.5, 2.0, 1.8]]}}
    nv_dk = (1 / 2.0) / (1 / 2.0 + 1 / 1.8)
    f, n = RS.fair_at(books, 20.5)
    assert n == 2 and f == pytest.approx((0.5 + nv_dk) / 2)
    v = RS.value_at(books, 20.5, "over")
    assert v["book"] == "dk" and v["ev"] == pytest.approx(2.0 * f - 1)              # the best over, against fair
    assert RS.value_at(books, 20.5, "under")["ev"] == pytest.approx(1.9 * (1 - f) - 1)
    assert RS.fair_at(books, 24.5) == (None, 0) and RS.value_at(books, 24.5, "over") is None   # one-sided: no fair
    assert RS.zscore(7, 10, .5) == pytest.approx(2 / math.sqrt(2.5)) and RS.zscore(3, 3, None) is None


class _FakeSeason:
    """The slice of nba_matchup.Season that rank_tables_blend reads. rate = what a team allowed per possession."""
    def __init__(self, rates, n, lg=1.0):
        self.rates, self.nn, self.lg = rates, n, lg
        self.by_team = {t: [] for t in rates}
        self.games, self.poss = {}, {}

    def _team_before(self, t, d):
        n = self.nn.get(t, 0)
        return n, 100.0 * n, {("G", "pts"): self.rates[t] * 100.0 * n}

    def _league_before(self, d):
        return 1, 100.0, {("G", "pts"): self.lg}

    def group_factors(self, t, d, g, lg=None, stats=None):
        return {"pts": self.rates[t] / self.lg}


def test_rank_tables_blend_moves_from_last_season_to_this_one():
    m = sqlite3.connect(":memory:")
    m.execute("CREATE TABLE games (gid TEXT, home_pts REAL, away_pts REAL)")
    prev = _FakeSeason({"A": 0.9, "B": 1.0, "C": 1.1}, {})          # last season: A the toughest, C the softest
    cur_rates = {"A": 1.2, "B": 1.0, "C": 0.8}                      # this season the other way round
    early = RS.rank_tables_blend(_FakeSeason(cur_rates, {"A": 2, "B": 2, "C": 2}), prev, m, "2026-10-26")
    late = RS.rank_tables_blend(_FakeSeason(cur_rates, {"A": 60, "B": 60, "C": 60}), prev, m, "2027-03-01")
    assert early["dvp"]["G"]["points"] == {"A": 1, "B": 2, "C": 3} and early["n"]["A"] == 2       # 2 games: last season
    assert late["dvp"]["G"]["points"] == {"A": 3, "B": 2, "C": 1}                                  # 60 games: this one
    assert early["teams"] == 3
    # last season fades evenly and is out from BLEND_UNTIL games, however far it was from this one
    assert RS.blend_k(0) == RS.BLEND_K and RS.blend_k(10) == pytest.approx(9) and RS.blend_k(25) == RS.blend_k(60) == 0
    far = _FakeSeason({"A": 0.1, "B": 1.0, "C": 20.0}, {})
    n25 = RS.rank_tables_blend(_FakeSeason(cur_rates, {"A": 25, "B": 25, "C": 25}), far, m, "2026-12-25")
    n24 = RS.rank_tables_blend(_FakeSeason(cur_rates, {"A": 24, "B": 24, "C": 24}), far, m, "2026-12-24")
    assert n25["dvp"]["G"]["points"] == {"A": 3, "B": 2, "C": 1} and n24["dvp"]["G"]["points"]["C"] == 3
    ui = pathlib.Path(RS.__file__).with_name("nba_research_ui.py").read_text()          # the page says the same share
    assert f"15 * Math.max(0, 1 - n / {RS.BLEND_UNTIL})" in ui and RS.BLEND_K == 15


def test_absences_mark_fresh_news():
    official = {(GD, 3): {"status": "Out", "team": "PHX"}, (GD, 4): {"status": "Out", "team": "PHX"}}
    rows = lambda gids: [("2026-09-%02d" % (i + 1), g, "PHX", "UTA", 1, 1, 30.0) + (None,) * 9 for i, g in enumerate(gids)]
    by_team = {3: {"PHX": rows([f"g{i}" for i in range(12)])},                   # played the team's last game
               4: {"PHX": rows([f"x{i}" for i in range(12)])}}                   # long gone: none of the last 2
    out = RS.absences(official, by_team, [GD], {"PHX": ["g10", "g11"]})[(GD, "PHX")]
    assert {a["pid"]: a["fresh"] for a in out} == {3: True, 4: False} and out[0]["mpg"] == 30.0


def _injury_fixture():
    m = MU.connect(pathlib.Path(tempfile.mkdtemp()) / "m.sqlite")
    PG = "INSERT INTO player_games (gid, team, pid, pos, starter, min) VALUES (?,?,?,?,?,?)"
    games = [(f"a{i}", "2025-26", f"2026-03-{i + 1:02d}") for i in range(10)] + [(f"b{i}", "2026-27", f"2026-10-2{i + 1}") for i in range(2)]
    for gid, s, d in games:
        m.execute("INSERT INTO games (gid, season, date, home, away, home_pts, away_pts) VALUES (?,?,?,?,?,100,90)", (gid, s, d, "PHX", "UTA"))
        i, last = int(gid[1:]), s == "2025-26"
        out = not last or i >= 6                               # X (10) hurt after game a5, still out this season
        if not out:
            m.execute(PG, (gid, "PHX", 10, "C", 1, 30))
        m.execute(PG, (gid, "PHX", 11, "G", 1, 32))                                   # A: starts either way
        m.execute(PG, (gid, "PHX", 12, "C" if out else "", int(out), 28 if out else 12))   # B: starts in X's place
        m.execute(PG, (gid, "PHX", 13, "", 0, 20 if out else 15))                     # C: +5 a game without X
        if last and i in (2, 3):
            m.execute(PG, (gid, "PHX", 15, "", 0, 12))         # Z: a bench player in 2 of the 8 games since his first
        if last and i >= 6:
            m.execute(PG, (gid, "PHX", 14, "", 0, 5))          # T: a two-way, 5 minutes
        if not last:
            m.execute(PG, (gid, "PHX", 16, "G", 1, 24))        # N: new this season, starts; never played beside X
        m.execute(PG, (gid, "UTA", 20, "G", 1, 34))            # Y: a starter who never missed a game
        m.execute(PG, (gid, "UTA", 21, "", 0, 18))             # W: the bench guard with the most minutes
        m.execute(PG, (gid, "UTA", 22, "", 0, 10))
        m.execute(PG, (gid, "UTA", 23, "", 0, 25))             # U: more minutes, but a forward
        if last:
            m.execute(PG, (gid, "SAC", 30, "F", 1, 31))        # K: all of last season for SAC, on PHX now
    m.commit()
    roster = {"10": ["PHX", "X Ten", "C"], "11": ["PHX", "A Eleven", "G"], "12": ["PHX", "B Twelve", "C"],
              "13": ["PHX", "C Thirteen", "F"], "14": ["PHX", "T Fourteen", "G"], "15": ["PHX", "Z Fifteen", "G"],
              "20": ["UTA", "Y Twenty", "G"], "21": ["UTA", "W TwentyOne", "G"], "22": ["UTA", "V TwentyTwo", "G"],
              "23": ["UTA", "U TwentyThree", "F"], "30": ["PHX", "K Thirty", "F"], "16": ["PHX", "N Sixteen", "G"]}
    d = "2026-10-26"
    official = {(d, 10): {"status": "Out", "team": "PHX", "reason": "Injury/Illness - Knee"},
                (d, 15): {"status": "Questionable", "team": "PHX", "reason": ""},
                (d, 11): {"status": "Questionable", "team": "PHX", "reason": ""},
                (d, 14): {"status": "Out", "team": "PHX", "reason": "G League - Two-Way"},
                (d, 30): {"status": "Out", "team": "PHX", "reason": ""},
                (d, 20): {"status": "Doubtful", "team": "UTA", "reason": ""},
                (d, 99): {"status": "Out", "team": "PHX", "reason": "", "player": "Not Indexed"}}
    args = (official, {(d, "PHX"): True, (d, "UTA"): True}, {d: {"published": "2026-10-26T21:30:00+00:00"}},
            [{"date_et": d, "home": "PHX", "away": "UTA"}], roster, ("2025-26", "2026-27"))
    return m, args


def test_injury_report_reads_who_took_the_minutes():
    m, args = _injury_fixture()
    out = RS.injury_report(m, *args)
    phx, uta = out["2026-10-26|PHX"], out["2026-10-26|UTA"]
    assert phx["listed"] and phx["published"].startswith("2026-10-26T21:30")
    assert [e["pid"] for e in phx["players"]] == [30, 10, 14, 99, 11, 15]      # Out by minutes, then Questionable
    # NEW: played in one of the team's last 2 games (A did; X has sat since last season)
    assert {e["pid"]: e["fresh"] for e in phx["players"]} == {30: False, 10: False, 14: False, 99: False, 11: True, 15: False}
    x = next(e for e in phx["players"] if e["pid"] == 10)
    # 4 games after he got hurt last season + this season's 2 (still on the team): 6 missed beside 6 played
    assert x["starter"] and x["missed"] == 6 and x["mpg"] == 30.0 and x["season"] == "2025-26"
    assert x["starts"] == {"pid": 12, "name": "B Twelve", "k": 6, "n": 6, "how": "games"}
    assert [(g["pid"], g["gain"], g["n"]) for g in x["minutes"]] == [(12, 16.0, 6), (13, 5.0, 6)]   # not A (+0)
    k = next(e for e in phx["players"] if e["pid"] == 30)                      # last season was SAC's: no PHX games
    assert k["missed"] == 0 and k["starts"] is None and k["minutes"] == [] and k["mpg"] == 31.0
    t = next(e for e in phx["players"] if e["pid"] == 14)                      # under 10 a game: listed, no read
    assert t["mpg"] == 5.0 and t["minutes"] == [] and t["starts"] is None
    z = next(e for e in phx["players"] if e["pid"] == 15)                      # in 2 of 8: the games he played are odd
    assert z["missed"] > 2 and z["minutes"] == [] and z["status"] == "Questionable"
    assert next(e for e in phx["players"] if e["pid"] == 99)["name"] == "Not Indexed"
    y = uta["players"][0]                                                      # never missed: the bench guard
    assert y["missed"] == 0 and y["starts"] == {"pid": 21, "name": "W TwentyOne", "k": None, "n": None, "how": "position"}


def test_mutants_injury_report():
    m, args = _injury_fixture()
    player = lambda out, pid: next(e for e in out["2026-10-26|PHX"]["players"] if e["pid"] == pid)

    def mutant(old, new):
        src = inspect.getsource(RS.injury_report)
        assert src.count(old) == 1, old
        ns = {}
        exec(compile(src.replace(old, new), "mutant", "exec"), RS.__dict__, ns)
        return ns["injury_report"](m, *args)
    # 1. his window stops at his last game (a sitting player's later games not counted as missed)
    real = RS.depth_read
    RS.depth_read = lambda boxes, x, mates, stays: real(boxes, x, mates, {})
    try:
        assert player(RS.injury_report(m, *args), 10)["missed"] != 6
    finally:
        RS.depth_read = real
    # 2. a bench player out more often than in still gets a read: teammates "gain" in the games he sat
    assert player(mutant("elif not starter and played < missed:", "elif False:"), 15)["minutes"]
    # 3. the starts read without a with-him baseline: N, who never played beside X, takes his spot
    assert player(mutant("and nw >= MIN_WITHOUT and so / no >= .5 and sw / nw < .5",
                         "and so / no >= .5 and (not nw or sw / nw < .5)"), 10)["starts"]["pid"] == 16
    # 4. a player with no game for the team gets the by-position guess anyway
    assert player(mutant("if starter and played:", "if starter:"), 30)["starts"] is not None
    # 5. NEW from every game he ever played, not the team's last 2: X, out since last season, reads as news
    assert player(mutant("if b[1] < d][-FRESH_GAMES:]", "if b[1] < d]"), 10)["fresh"] is True


def test_mutants_research_plus():
    """Each guard above must fail on the bug it exists for."""
    import importlib
    src = pathlib.Path(RS.__file__).read_text()
    cases = (
        ("snapshot reading of the change log (the 2026-10-26 audit bug)",
         "        k = (gid, pid, stat, book)\n", "        k = (gid, pid, stat, book)\n        state[k] = {} if k not in dirty else state[k]\n",
         test_replay_carries_the_board_forward),
        ("no blend: this season's 2 games decide", "f[st_] = (n * r + kn * pf * lg_r) / (n + kn) / lg_r",
         "f[st_] = r / lg_r", test_rank_tables_blend_moves_from_last_season_to_this_one),
        ("every absence is fresh", '"fresh": any(g in played for g in (team_last or {}).get(team, []))',
         '"fresh": True', test_absences_mark_fresh_news))
    for tag, a, b, test in cases:
        assert src.count(a) == 1, tag
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "nba_research.py").write_text(src.replace(a, b))
        sys.path.insert(0, str(d))
        saved = sys.modules.pop("nba_research")
        try:
            mut = importlib.import_module("nba_research")
            globals()["RS"] = mut
            try:
                test()
            except AssertionError:
                continue                                  # caught
            raise AssertionError(f"MUTANT survived: {tag}")
        finally:
            globals()["RS"] = saved
            sys.modules["nba_research"] = saved
            sys.path.remove(str(d))


def test_lineups_flags_new_starters_and_missing_regulars():
    import zlib
    lc = sqlite3.connect(":memory:")
    lc.execute("CREATE TABLE snaps (fetched_at TEXT, date_et TEXT, sha TEXT, body BLOB)")
    P = lambda pid, nm, pos, st="Confirmed", ro="Active", ts="2026-10-26T22:32:00": {
        "personId": pid, "playerName": nm, "position": pos, "lineupStatus": st, "rosterStatus": ro, "timestamp": ts}
    early = {"games": [{"gameId": "G1", "homeTeam": {"teamAbbreviation": "PHX", "players": [P(1, "A One", "PG", "Expected")]}}]}
    late = {"games": [{"gameId": "G1", "homeTeam": {"teamAbbreviation": "PHX", "players": [
        P(2, "B Two", "SG"), P(3, "C Three", "SF"), P(1, "A One", "PG"), P(4, "D Four", "PF", ts="2026-10-26T22:40:00"),
        P(9, "New Nine", "C"), P(5, "E Five", ""), P(6, "F Six", "", ro="Inactive")]},              # NBA.com's order
        "awayTeam": {"teamAbbreviation": "SAC", "players": [P(20, "Exp Twenty", "PG", "Expected")]}}]}
    lc.execute("INSERT INTO snaps VALUES ('2026-10-26T20:00:00+00:00', ?, 'a', ?)", (GD, zlib.compress(json.dumps(early).encode())))
    lc.execute("INSERT INTO snaps VALUES ('2026-10-26T23:00:00+00:00', ?, 'b', ?)", (GD, zlib.compress(json.dumps(late).encode())))
    # PHX's last 10 games before tonight: 1-5 start every one (5 is its regular center); an older game does not count
    boxes = {"PHX": [(f"g{i}", f"2026-10-{i + 1:02d}", "2026-27", {**{k: (1, 30) for k in (1, 2, 3, 4, 5)}, 9: (0, 12)})
                     for i in range(11)] + [("g99", GD, "2026-27", {7: (1, 30)})]}           # tonight's own: not before it
    boxes["SAC"] = [(f"s{i}", f"2026-10-2{i}", "2026-27", {21: (1, 30)}) for i in (1, 3)]      # 2 games this season
    boxes["SAC"] += [(f"o{i}", f"2026-03-{i + 1:02d}", "2025-26", {22: (1, 30)}) for i in range(10)]   # last season's
    out = RS.lineups(lc, ["2026-10-25", GD, "2026-10-27"], boxes, {(GD, 5): {"status": "Questionable"}, (GD, 2): {"status": "Questionable"},
                                                    ("2026-10-25", 3): {"status": "Out"}})              # another date's: not tonight's
    assert out[f"{GD}|SAC"]["usual"] == [] and out[f"{GD}|SAC"]["missing"] == []      # under 3 this season: nothing marked
    e = out[f"{GD}|PHX"]
    assert e["status"] == "Confirmed" and e["at"] == "2026-10-26T22:40:00"                     # the latest snapshot
    assert [s[0] for s in e["starters"]] == [1, 2, 3, 4, 9] and e["starters"][4] == [9, "New Nine", "C", None]   # PG to C
    assert e["starters"][1] == [2, "B Two", "SG", "Questionable"]                            # a posted starter's report status
    assert e["starters"][2] == [3, "C Three", "SF", None]                                    # tonight's report only
    assert sorted(e["usual"]) == [1, 2, 3, 4, 5] and e["missing"] == [[5, "E Five", "Questionable"]]
    assert e["inactive"] == [[6, "F Six"]] and out[f"{GD}|SAC"]["status"] == "Expected"
    assert not any(k.startswith("2026-10-27") for k in out)                                    # no snapshot yet


def test_closing_boards_keep_started_games_props():
    d = pathlib.Path(tempfile.mkdtemp())
    q = sqlite3.connect(d / "lines.sqlite")
    q.execute("CREATE TABLE quotes (seen_at TEXT, book TEXT, gid TEXT, tip_utc TEXT, pid INTEGER, player TEXT, stat TEXT, "
              "line REAL, side TEXT, odds REAL)")
    tip = "2026-10-26T23:00:00"
    rows = [("2026-10-26T20:00:00", "fd", 5, "Coby White", "points", 18.5, "over", 1.98), ("2026-10-26T20:00:00", "fd", 5, "Coby White", "points", 18.5, "under", 1.86),
            ("2026-10-26T20:00:00", "fd", 5, "Coby White", "points", 21.5, "over", 3.1),
            ("2026-10-26T23:20:00", "fd", 5, "Coby White", "points", 25.5, "over", 1.9),        # in-game: not the close
            ("2026-10-26T23:20:00", "fd", 5, "Coby White", "points", 25.5, "under", 1.9)]
    q.executemany("INSERT INTO quotes VALUES (?,?, 'G1', ?, ?,?,?,?,?,?)", [(t, b, tip, p, n, s, ln, sd, o) for t, b, p, n, s, ln, sd, o in rows])
    q.commit()
    cache = d / "close.json"
    out, names = RS.closing_boards(q, ["G1"], cache=cache)
    fd = out[("G1", 5, "points")]["fd"]
    assert fd["rungs"] == [[18.5, 1.98, 1.86], [21.5, 3.1, None]] and fd["main"] == 18.5 and names[("G1", 5)] == "Coby White"
    q.execute("DELETE FROM quotes"); q.commit()                     # a started game's board never changes: the cache serves
    out2, names2 = RS.closing_boards(q, ["G1"], cache=cache)
    assert out2 == out and names2 == names


def test_schedule_spots():
    g = lambda gid, d, home, away, st="": {"gid": gid, "date_et": d, "home": home, "away": away, "status_text": st}
    sched = [g("a", "2026-10-20", "BOS", "NYK"), g("b", "2026-10-22", "MIA", "BOS"), g("c", "2026-10-23", "ORL", "BOS"),
             g("p", "2026-10-24", "ATL", "BOS", "PPD"),                                   # postponed: not a game
             g("d", "2026-10-25", "CHA", "BOS"), g("e", "2026-10-26", "BOS", "NYK"), g("f", "2026-10-29", "NYK", "MIA")]
    sp = RS.schedule_spots(sched, ["a", "c", "d", "e", "f"])
    assert sp["a"]["BOS"] == {"rest": None, "b2b": False, "g3in4": False, "g4in6": False, "trip": None}
    assert sp["c"]["BOS"] == {"rest": 0, "b2b": True, "g3in4": True, "g4in6": False, "trip": [2, 3]}   # 20, 22, 23
    assert sp["d"]["BOS"]["trip"] == [3, 3] and sp["d"]["BOS"]["g3in4"] and sp["d"]["BOS"]["rest"] == 1
    assert sp["e"]["BOS"] == {"rest": 0, "b2b": True, "g3in4": True, "g4in6": True, "trip": None}   # 22, 23, 25, 26
    assert sp["e"]["NYK"]["rest"] == 5 and sp["e"]["NYK"]["trip"] == [2, 2] and sp["f"]["MIA"]["trip"] == [1, 1]   # NYK away the 20th too; MIA home the 22nd
    assert "b" not in sp and "p" not in sp


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_combo_stats():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    # A: points over 20.5 in g1-g5; B (a teammate who sat g3): rebounds under 6.5; C: never played with them
    a = [{"gid": f"g{k}", "date": f"2026-10-2{k}", "v": v} for k, v in enumerate([25, 18, 30, 22, 21], 1)]
    b = [{"gid": f"g{k}", "date": f"2026-10-2{k}", "v": v} for k, v in [(1, 4), (2, 5), (4, 9), (5, 3)]]
    b.append({"gid": "g0", "date": "2025-04-01", "v": 2})                     # last season, A had no game: not shared
    c = [{"gid": "x1", "date": "2026-10-21", "v": 10}]
    (d / "t.js").write_text("""
const C = require('./core.js');
const a = %s, b = %s, c = %s;
const legs = [{logs: a, line: 20.5, side: 'over'}, {logs: b, line: 6.5, side: 'under'}];
console.log(JSON.stringify([C.comboStats(legs, 'all', '2026-27'), C.comboStats(legs, 'l10', '2026-27').n,
  C.comboStats(legs.concat([{logs: c, line: 5, side: 'over'}]), 'all', '2026-27').n,
  C.comboStats([{logs: a, line: 20.5, side: 'over'}, {logs: a.map(x => Object.assign({}, x, {v: x.v / 5})), line: 4.5, side: 'over'}], 'all', '2026-27')]));
""" % (json.dumps(a), json.dumps(b), json.dumps(c)))
    full, l10, none, same = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True, cwd=d).stdout)
    assert [x["gid"] for x in full["games"]] == ["g1", "g2", "g4", "g5"]          # the games both played, oldest first
    assert [x["all"] for x in full["games"]] == [True, False, False, True] and (full["k"], full["n"]) == (2, 4)
    assert full["each"] == [0.75, 0.75] and full["indep"] == 0.5625 and full["rate"] == 0.5
    assert l10 == 4 and none == 0
    assert (same["k"], same["n"]) == (2, 5)                    # one player's two props share every game; only 25 → 5, 30 → 6 hit both


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_price_sorts_follow_the_book_filter():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    # A: FanDuel's best by far, DraftKings poor; B: the reverse. Filtered to DraftKings, B's price and value lead
    q = lambda o, u: {"main": 20.5, "rungs": [[20.5, o, u]]}
    props = [{"id": "A", "main": 20.5, "books": {"fd": q(2.4, 1.6), "dk": q(1.7, 2.1)}},
             {"id": "B", "main": 20.5, "books": {"fd": q(1.8, 2.0), "dk": q(2.0, 1.8)}}]
    (d / "t.js").write_text("""
const C = require('./core.js'), ps = %s, ids = l => l.map(p => p.id);
console.log(JSON.stringify([ids(C.sortProps(ps, 'odds', 'desc', () => [], 'over', '2026-27')), ids(C.sortProps(ps, 'odds', 'desc', () => [], 'over', '2026-27', 'dk')),
  ids(C.sortProps(ps, 'value', 'desc', () => [], 'over', '2026-27', 'dk')), C.valueAt(ps[0], 20.5, 'over', 'dk').book]));
""" % json.dumps(props))
    allb, dk, dkv, book = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True, cwd=d).stdout)
    assert allb == ["A", "B"] and dk == ["B", "A"] and dkv == ["B", "A"] and book == "dk"


def test_page_navigation_guards():
    html = UI.page()
    # game cards' tap handler stays on the cards (the chart bars carry data-gid too); a stale game filter goes with its day
    # the games sit above the market rail, where every other view has them (the user, 2026-12-28)
    assert html.index('id="gcs" aria-label="Games"') < html.index('<nav class="mt ml" aria-label="Markets">')
    assert '$$("[data-gid]", gcs)' in html and 'if (ST.gid !== "all" && !D.games.some(g => g.gid === ST.gid && g.date === ST.date)) ST.gid = "all";' in html
    # a books-table line only when it is a number; the line sheet's −/+ are a draft until Done
    assert '$$("button.bl", pg)' in html and "if (isFinite(l) && DT.line !== l)" in html and "const done = () => { closeSheet(); if (DT.line !== v)" in html
    # the Matchup page's search goes back as deep as the app went; a late player load or box score opens only where it was asked
    assert "history.go(-Math.max(1, navDepth()))" in html and "d: navDepth() + 1" in html
    assert "if (tok === OPEN_N && CUR === at) openProp(id, push)" in html and "if (SHEET_N !== n0 || CUR !== at || MUP !== mu) return;" in html
    # a refresh: side files refetch, an open page redraws only if its data moved, after a finger lifts, keeping the game log open
    assert "REFS = null; ROLES = null;" in html and "if (CUR && pageSig(CUR) !== pg0) redrawPage();" in html and "if (PDOWN) { REDRAW = true; return; }" in html


def test_a_locked_store_is_asked_again():
    import sqlite3

    class Q:
        def __init__(self, fails, msg="database is locked"):
            self.fails, self.msg, self.n = fails, msg, 0

        def execute(self, sql, args=()):
            self.n += 1
            if self.n <= self.fails:
                raise sqlite3.OperationalError(self.msg)
            return self

        def fetchall(self):
            return [("fd", "2026-12-25T01:00:00", "G1", 1, "A B", "points", 10.5, "over", 1.9)]
    q = Q(2)
    assert RS.book_quotes(q, ["G1"])[1] == {("G1", 1): "A B"} and q.n == 3
    for bad, n in ((Q(9), 3), (Q(9, "no such table: board"), 1)):       # still locked, or broken: it says so
        try:
            RS.book_quotes(bad, ["G1"])
            raise AssertionError("must raise")
        except sqlite3.OperationalError:
            assert bad.n == n


def test_page_labels_stay_put():
    html = UI.page()
    # the stat's number sits at the bar's foot whatever is drawn over it; each tab's word keeps its own layer over the pill
    assert "vy = vin ? B - 3.5 : B - hv - 4;" in html and "vy = B - hv + 16" not in html
    assert ".pill2~button{will-change:transform}" in html


def test_page_boots_from_its_last_copy_and_animates_swaps():
    html = UI.page()
    # no pull to refresh (the user found it bad); the 2-minute refresh and the back-from-another-app refresh stay
    assert "pullRefresh" not in html and ".ptr" not in html and "setInterval(load, 120000)" not in html and '"visibilitychange"' in html
    # a launch draws the phone's last copy (Cache Storage) while the fresh one downloads; no "Feed delayed" off a stale copy
    assert 'caches.open(CACHE).then(c => c.match(dataUrl()))' in html and "if (j && !D && !FRESH) apply(j);" in html
    assert 'if (FRESH && (Date.now() - iso(D.generated_at).getTime()) / 60000 > 10) out.push("Feed delayed");' in html
    assert "function prefetch() { if (SPORT === \"nba\") { refsLoad(); rolesLoad(); playerIndex(); } prefetchOther(); }" in html and "setTimeout(prefetch, 1500)" in html
    # swaps rise in; Over / Under, the combo window and the Injuries switch slide their pills; Live's bars grow on entry
    # smooth: a tap writes over what is there (the pressed button, the photo and the chart stay), pages and sheets move
    # from where they are, boxes that open push what is under them, and a background refresh waits for a still screen
    assert "if (kept) morph(pg, body); else pg.innerHTML = body;" in html and "if (again) morph(cw, chart2(" in html
    assert 'glide(pg, "X", "off", 380)' in html and 'glide(s, "Y", "off", 340)' in html and "m.onclick = () => { MUP.more = !MUP.more; resize(el, vsTable); };" in html
    assert ".then(text => D ? calm(4000).then(() => text) : text)" in html
    assert html.count("swapIn(") >= 9 and '<span class="ou" role="group" aria-label="Side"><span class="pill2">' in html
    assert '<div class="seg cbw" role="group" aria-label="Games"><span class="pill2">' in html and ".lvin .lvbar i{" in html


def test_league_switch_checks_before_it_downloads():
    html = UI.page()
    # the next sport's file, prefetched: its Last-Modified kept, parsed once the page is idle; a switch to a sport in
    # hand asks with a HEAD and downloads only a newer file (no 2-5 MB parse on every tap of the league button)
    assert 'const m = r.headers.get("Last-Modified"); return r.text().then(t => [t, m]);' in html
    assert "DATA[other] = JSON.parse(x[0]); LASTMOD[other] = x[1] || LASTMOD[other];" in html and "x && idle(() =>" in html
    assert "if (D && LAST_MOD) { CHECK_AT = 0; freshen(); } else load();" in html
    assert "const sp = SPORT;\n  fetch(dataUrl() + \"?t=\" + Date.now(), {method: \"HEAD\"" in html   # a HEAD from before a switch: dropped
    assert "CHECKING = false; if (sp !== SPORT) { CHECK_AT = 0; freshen(); }" in html     # ... and the new sport's asked for
    # back to a sport: its rows as built, when its data is the same (not rebuilt and re-decoded every switch); the one
    # after it prefetched
    assert "KEPT[SPORT] = [D, ROWS, RATES];" in html and "const kept = KEPT[to] && KEPT[to][0] === DATA[to] ? KEPT[to] : null;" in html
    assert "ROWS = kept ? kept[1] : new Map(); RATES = kept ? kept[2] : new Map();" in html
    assert "else load();   // in hand: a HEAD for it, the download only when newer\n    prefetchOther();" in html


def test_prop_page_lays_out_once_a_tap():
    html = UI.page()
    # the scroll positions read before any write, set after them; the charts read the width kept on a resize, not
    # innerWidth (a forced layout after the writes before them)
    assert "const cw = $(\"#chw\"), sl = first ? 0 : cw.scrollLeft, atEnd = first || sl + cw.clientWidth >= cw.scrollWidth - 4;" in html
    assert 'renderProp(was ? undefined : "open"); afterWrites(() => { pg.scrollTop = 0; });' in html
    assert "afterWrites(() => { cw.scrollLeft = atEnd ? cw.scrollWidth : sl; });" in html and "window.innerWidth, 520" not in html
    assert html.count("Math.min(VW, 520)") == 3 and 'window.addEventListener("resize", () => { VW = window.innerWidth; });' in html
    # an opening page draws what shows; the game script, the schedule and the rest once it has slid in, when idle
    assert 'if (!opening) { $("#pgs").innerHTML = gameScript(' in html
    assert 'PX.lazy = setTimeout(() => idle(() => { if (PX && PX.p === p) updateProp("rest"); }), 500);' in html
    # headshots decode off the main thread; WOWY's minutes without toLocaleString (slow, a row at a time)
    assert html.count('<img class="hs" alt="" loading="lazy" decoding="async" src=') == 3 and "Math.round(s / 60).toLocaleString()" not in html


def test_page_fits_the_phone():
    html = UI.page()
    # the canvas is the page's colour: a view shorter than the screen (WOWY, a quiet NFL board) ends without a black band
    assert "html,body{background:#0f0f0f}" in html and '<meta name="theme-color" content="#0f0f0f">' in html
    # a scrolling chart keeps its labels: a strip over the screen's edge (sticky against the content edge, so -15.3)
    assert "const pin = W > W0;" in html and "if (!pin) o.push(axis);" in html
    assert '<div class="c2s"><svg class="c2 c2y" width="${AX + 15.3}"' in html
    assert ".c2s svg.c2y{position:sticky;left:-15.3px;" in html and "margin:0 -35px 0 -15.3px" in html
    # an NFL injury row with a practice line is taller, so the line isn't cut; two tabs, a narrower capsule
    assert '${e.practice ? " irp" : ""}' in html and ".pr.irp{height:130px;" in html and '.tbc[data-n="2"]{width:168px}' in html
    assert '<div class="kv nws"><span>News · ${esc(n.source)}' in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_pills_measure_after_the_writes():
    html = UI.page()
    cut = lambda pre, end: html[html.index(pre): html.index(end, html.index(pre)) + len(end)]
    src = cut("const SLIDES = [], AFTER = [];", "AFTER.splice(0).forEach(f => f());\n}\n")
    mm = cut("const mm = s =>", ";")
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "t.js").write_text("""const window = {innerWidth: 390, addEventListener() {}};
const log = [];
const btn = (n, x, w) => ({isConnected: true, get offsetWidth() { log.push("r"); return w; }, get offsetHeight() { log.push("r"); return 30; },
  get offsetLeft() { log.push("r"); return x; }, get offsetTop() { log.push("r"); return 2; }});
const box = (b, pw) => { const st = {}, pill = {style: new Proxy(st, {set(t, k, v) { log.push("w"); t[k] = v; return true; }}),
  get offsetWidth() { log.push("f"); return 0; }}; return {dataset: pw ? {pw: pw} : {}, st: st, q: {".pill2": pill, '[aria-pressed="true"]': b}}; };
const $ = (s, r) => r.q[s];
""" + src + "\n" + mm + """
const A = box(btn("a", 10, 40)), B = box(btn("b", 100, 60), 50);
slide(A, true); slide(B); afterWrites(() => log.push("after")); log.push("sync");
setTimeout(() => console.log(JSON.stringify({log: log, a: A.st, b: B.st, mm: [0, 999, 1234, 1234567].map(v => mm(v * 60))})), 0);
""")
    out = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    L = out["log"]
    # nothing measured in the tap's own code; then every read before the first write (one layout), the after-work last
    assert L[0] == "sync" and L.index("w") > max(i for i, x in enumerate(L) if x == "r") and L[-1] == "after"
    assert out["a"]["transform"] == "translate(10px,2px)" and out["a"]["width"] == "40px" and out["a"]["transition"] == ""
    assert out["b"]["transform"] == "translate(105px,2px)" and out["b"]["width"] == "50px" and "transition" not in out["b"]
    assert out["mm"] == ["0", "999", "1,234", "1,234,567"]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_slate_day_moves_on_once_the_night_is_over():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    (d / "t.js").write_text("""
const C = require('./core.js'), D = ['2026-10-26', '2026-10-27'];
const g = (gid, date, state) => ({gid, date, state}), p = (gid, closed) => ({gid, closed});
const finals = [g('a', D[0], 'final'), g('b', D[0], 'final'), g('c', D[1], 'pregame')];
const late = [g('a', D[0], 'final'), g('b', D[0], 'live'), g('c', D[1], 'pregame')];
const props = [p('a', true), p('b', true), p('c', false)], noLines = [p('a', true), p('b', true)];
console.log(JSON.stringify([
  C.slateDay(D, finals, props, null), C.slateDay(D, finals, props, D[0]),      // the night is over, tomorrow has lines
  C.slateDay(D, late, props, D[0]), C.slateDay(D, late, props, null),          // a late game still on: tonight stays
  C.slateDay(D, finals, noLines, D[0]), C.slateDay(D, finals, noLines, null),  // over, but no lines for tomorrow yet
  C.slateDay(D, finals, props, '2026-10-25'), C.slateDay(D, finals, props, D[1])]));
""")
    out = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True, cwd=d).stdout)
    assert out == ["2026-10-27", "2026-10-27", "2026-10-26", "2026-10-26", "2026-10-26", "2026-10-26", "2026-10-27", "2026-10-27"]


def test_page_names_days_by_the_phones_date_and_finished_slates_by_name():
    html = UI.page()
    assert "ST.date = slateDay(D.dates, D.games, D.props, AUTO_DAY ? ST.date : null);" in html and "AUTO_DAY = false; if (ST.date !== b.dataset.date)" in html
    assert "if (HIDDEN_AT && Date.now() - HIDDEN_AT > 1800000) AUTO_DAY = true;" in html          # back after 30+ min: choose again
    assert 'const lab = dayName(ST.date);' in html and '"Yesterday"' in html and 'm === "live" && !liveNow ? "Results"' in html
    assert "<b>All games final</b>" in html and 'id="gonext"' in html


def test_a_slate_leaves_when_its_last_game_ends():
    # 7:30 PM ET, the night's one live game has just gone final (the other is postponed): the page moves on to the next
    # slate at once, the 6 AM ET hold notwithstanding; while that game is still on, the night stays (as built(NOW))
    final = [dict(g, status=3, status_text="Final") if g["gid"] == "G1" else g for g in SCHED]
    def final_box(gid):
        b = live_box(gid)
        return dict(b, gameStatus=3, gameStatusText="Final")
    over = built(NOW, final, final_box)
    assert over["dates"] == ["2026-10-27", "2026-10-28"] and {g["gid"] for g in over["games"]} == {"G3"}
    assert all(p["gid"] == "G3" for p in over["props"])
    # the schedule still says live but the box score says final: the box wins, the night is over
    lagging = built(NOW, SCHED, final_box)
    assert lagging["dates"][0] == "2026-10-27"
    assert built(NOW)["dates"][0] == GD                                            # still being played: the night stays


def test_tracking_reads_a_night_posted_part_way():
    c = sqlite3.connect(":memory:")
    for t in ("tracking", "posted"):
        c.execute(f"CREATE TABLE {t} (date TEXT, player_id INTEGER, potential_ast REAL, reb_chances REAL)")
    c.execute("INSERT INTO tracking VALUES ('2026-12-22', 1, 9, 6)")
    c.executemany("INSERT INTO posted VALUES (?, ?, ?, ?)", [("2026-12-23", 1, 14, 5), ("2026-12-23", 2, 3, None), ("2026-12-22", 1, 1, 1)])
    assert RS.tracking(c, [1, 2]) == {("2026-12-22", 1): (9, 6), ("2026-12-23", 1): (14, 5), ("2026-12-23", 2): (3, 0)}
    c.execute("DROP TABLE posted")                                  # a store from before the table
    assert RS.tracking(c, [1, 2]) == {("2026-12-22", 1): (9, 6)}


def test_projected_lineups_fill_in_for_who_is_out():
    # MIN, 10 games: A B C D E start; when E sat (3 games) F started; G and H come off the bench (G more minutes)
    box = lambda i, five, bench: (f"m{i}", f"2026-10-{10 + i}", "2026-27",
                                  {**{p: (1, 32.0) for p in five}, **{p: (0, m) for p, m in bench.items()}})
    sat = {7, 8, 9}
    mins = [box(i, [1, 2, 3, 4, 6] if i in sat else [1, 2, 3, 4, 5], {7: 20.0, 8: 12.0} if i in sat else {6: 18.0, 7: 20.0, 8: 12.0})
            for i in range(10)]
    boxes = {"MIN": mins, "WAS": [box(i, [11, 12, 13, 14, 15], {}) for i in range(10)], "NEW": [box(0, [21, 22, 23, 24, 25], {})]}
    roster = {"1": ["MIN", "Ay G", "G"], "2": ["MIN", "Bee F", "F"], "3": ["MIN", "Cee C", "C"], "4": ["MIN", "Dee G", "G"],
              "5": ["MIN", "Eee F", "F"], "6": ["MIN", "Eff F", "F"], "7": ["MIN", "Gee G", "G"], "8": ["MIN", "Aitch C", "C"],
              "11": ["WAS", "W1", "G"], "21": ["NEW", "N1", "G"]}
    D = "2026-10-27"
    official = {(D, 5): {"status": "Out"}, (D, 4): {"status": "Questionable"}, (D, 3): {"status": "Doubtful"}}
    games = [{"date_et": D, "home": "MIN", "away": "WAS"}, {"date_et": D, "home": "NEW", "away": "CHI"}]
    out = RS.projected_lineups(games, boxes, official, roster, {f"{D}|WAS": {"status": "Confirmed"}})
    assert set(out) == {f"{D}|MIN"}                          # WAS posted; NEW (1 game) and CHI (none) too early to project
    m = out[f"{D}|MIN"]
    five = [s[0] for s in m["starters"]]
    # E (Out) -> F, who started when E sat; C (Doubtful, never missed a start) -> H, the other center (over G's minutes)
    assert sorted(five) == [1, 2, 4, 6, 8] and sorted(m["subs"]) == [[6, 5, "Eee F"], [8, 3, "Cee C"]]
    # no starts by slot: their listed positions put the five PG to C (G: PG or SG, F: SF or PF), ties in the order found
    assert [s[:3] for s in m["starters"]] == [[1, "Ay G", "PG"], [4, "Dee G", "SG"], [2, "Bee F", "SF"], [6, "Eff F", "PF"], [8, "Aitch C", "C"]]
    assert dict((s[0], s[3]) for s in m["starters"])[4] == "Questionable" and m["status"] == "Projected"
    assert sorted(x[0] for x in m["missing"]) == [3, 5]
    # last season G started twice for C: this season's bench and positions decide, so the other center still starts
    full = {p: (1, 30.0) for p in (1, 2, 3, 4, 5)}
    ls = [("p0", "2026-03-01", "2025-26", full)] + [(f"p{i}", f"2026-03-0{i + 1}", "2025-26", {**{p: (1, 30.0) for p in (1, 2, 4, 5)}, 7: (1, 30.0)})
                                                    for i in (1, 2)]
    m2 = RS.projected_lineups(games, dict(boxes, MIN=ls + mins), official, roster, {})[f"{D}|MIN"]
    assert sorted(m2["subs"]) == [[6, 5, "Eee F"], [8, 3, "Cee C"]]
    # the slots they start in: this season's starts (D at PG, though A started there last season), then last season's
    # (F at SF over B), then the listed position; a guard who starts at SF this season goes there
    slots = {4: {"PG": [6, 0]}, 1: {"PG": [0, 20], "SG": [0, 3]}, 6: {"SF": [0, 9]}}
    m3 = RS.projected_lineups(games, boxes, official, roster, {f"{D}|WAS": {}}, slots)[f"{D}|MIN"]
    assert [s[:3] for s in m3["starters"]] == [[4, "Dee G", "PG"], [1, "Ay G", "SG"], [6, "Eff F", "SF"], [2, "Bee F", "PF"], [8, "Aitch C", "C"]]
    slots[1] = {"SF": [2, 0]}
    m4 = RS.projected_lineups(games, boxes, official, roster, {f"{D}|WAS": {}}, slots)[f"{D}|MIN"]
    assert [s[:3] for s in m4["starters"]] == [[4, "Dee G", "PG"], [2, "Bee F", "SG"], [1, "Ay G", "SF"], [6, "Eff F", "PF"], [8, "Aitch C", "C"]]


def test_start_slots_count_box_score_starts():
    m = sqlite3.connect(":memory:")
    m.execute("CREATE TABLE games (gid TEXT, season TEXT, date TEXT)")
    m.execute("CREATE TABLE player_games (gid TEXT, pid INTEGER, pos TEXT, starter INTEGER)")
    m.executemany("INSERT INTO games VALUES (?, ?, ?)", [("a", "2026-27", "2026-10-30"), ("b", "2026-27", "2026-11-01"),
                                                         ("c", "2025-26", "2026-03-01"), ("d", "2024-25", "2025-03-01")])
    m.executemany("INSERT INTO player_games VALUES (?, ?, ?, ?)", [("a", 1, "PG", 1), ("b", 1, "PG", 1), ("c", 1, "SG", 1),
                                                                   ("d", 1, "SF", 1), ("a", 2, "", 0), ("b", 3, "C", 1)])
    s = RS.start_slots(m, ("2025-26", "2026-27"))
    assert {p: dict(v) for p, v in s.items()} == {1: {"PG": [2, 0], "SG": [0, 1]}, 3: {"C": [1, 0]}}   # 2024-25: not counted
    assert RS.slot_five([], {}, lambda p: "") == []
    # no starts: the listed position's first group before its second (an F-G at a forward slot, a G-F at a guard slot)
    gen = {10: "F-G", 11: "G-F", 12: "G", 13: "F", 14: "C"}.get
    assert RS.slot_five([10, 11, 12, 13, 14], {}, gen) == [(11, "PG"), (12, "SG"), (10, "SF"), (13, "PF"), (14, "C")]


def _min_season():
    """MIN's 10 games: A B C D E start (32), F G H J K L come off the bench; J (18) and L (20) sat the last 5 hurt, K (18)
    was traded. In game 2 C, E and K all sat: tonight's absences once before (ROLE1 v3's WOWY game)."""
    import nba_role as RL
    rows = []
    for i in range(10):
        d = f"2026-10-{10 + i:02d}"
        mins = {1: 32, 2: 32, 3: 32, 4: 32, 5: 32, 6: 20, 7: 16, 8: 12, 10: 18, **({9: 18, 12: 20} if i < 5 else {}),
                **({13: 10} if i < 3 else {})}                                   # M: 3 games, then traded
        if i == 2:
            mins = {1: 38, 2: 38, 4: 38, 6: 30, 7: 26, 8: 20, 9: 30, 12: 20}
        rows += [{"gid": f"m{i}", "date": d, "team": "MIN", "pid": p, "min": float(m), "fga": 8, "fta": 2, "fg3a": 3, "fg3m": 1,
                  "reb": 4, "ast": 2, "pts": 10} for p, m in mins.items()]
    rows += [{"gid": "w0", "date": "2026-10-12", "team": "WAS", "pid": 11, "min": 30.0, "fga": 8, "fta": 2, "fg3a": 3,
              "fg3m": 1, "reb": 4, "ast": 2, "pts": 10}]
    groups = {1: "G", 2: "G", 3: "C", 4: "F", 5: "F", 6: "F", 7: "G", 8: "C", 9: "G", 10: "F", 12: "C"}
    return types.SimpleNamespace(season=RL.Season(rows), priors=RL.Priors([], groups), groups=groups), RL


def test_projected_minutes_for_who_can_play_tonight():
    rd, RL = _min_season()
    D = "2026-10-21"
    roster = {str(p): ["MIN", f"Player {p}", "G"] for p in (*range(1, 10), 12)} | {"10": ["WAS", "Player 10", "F"], "11": ["WAS", "W", "G"],
                                                                                "13": ["WAS", "Player 13", "G"]}
    official = {(D, 5): {"status": "Out"}, (D, 3): {"status": "Doubtful"}, (D, 4): {"status": "Questionable"},
                (D, 9): {"status": "Available"}, ("2026-10-20", 7): {"status": "Out"},           # another date's: not tonight's
                (D, 13): {"status": "Available"}}                                                # M: on WAS's report now
    lu = {f"{D}|MIN": {"status": "Expected", "starters": [[1, "A", "PG"], [2, "B", "SG"], [4, "D", "SF"], [6, "F", "PF"], [7, "G", "C"]],
                       "inactive": [[8, "H"], [12, "L"]]}}                  # L: out 5 games, already in everyone's last 5
    games = [{"date_et": D, "home": "MIN", "away": "WAS"}, {"date_et": D, "home": "NEW", "away": "CHI"}]
    out = RS.projected_minutes(rd, games, official, lu, roster)
    assert set(out) == {f"{D}|MIN", f"{D}|WAS"}                    # NEW and CHI: no games yet
    m = out[f"{D}|MIN"]
    # in: the last 3 games' players and J (back: tonight's report, not Out); out: E (Out), C (Doubtful), H (inactive),
    # K and M (the roster has them on WAS now). The absent regulars' minutes (C, E, K: absence game 1) are shared out
    assert sorted(r[0] for r in m) == [1, 2, 4, 6, 7, 9]
    ref = RL.project(rd.season, rd.priors, rd.groups, "MIN", D, {1, 2, 4, 6, 7, 9}, {3, 5, 10}, mode="v3")
    assert {r[0]: (r[2], r[3]) for r in m} == {p: (round(v["min"], 1), round(v["base_min"], 1)) for p, v in ref.items()}
    assert [r[2] for r in m] == sorted((r[2] for r in m), reverse=True)                     # the most minutes first
    st = {r[0]: r[4] for r in m}
    assert st[4] == "Questionable" and st[9] == "Available" and st[7] is None and {r[0]: r[1] for r in m}[1] == "Player 1"
    assert all(r[2] > r[3] for r in m if r[0] in (1, 2, 4, 6, 7))    # three regulars out: everyone else plays more
    assert abs(sum(r[2] for r in m) - 240) < 0.5


def test_role_minutes_by_role():
    # T's 6 games: A starts (39), B off the bench (20), C a big bench player (30), D a regular starter (30), E off the bench
    # (15) then starting twice (25), F deep bench (5, 2 games), G H the bench (20: the 20-and-up bucket), I J (15), L 2
    # starts of 3 minutes
    gs = [f"g{i}" for i in range(6)]
    box = lambda i: {**{1: 39, 2: 20, 3: 24 if i == 1 else 30, 4: 30, 5: 25 if i >= 4 else 15}, **({6: 5} if i in (0, 3) else {}),
                     **{7: 20, 8: 20, 9: 15, 10: 15}, **({12: 3} if i >= 4 else {})}
    prior = [(f"2026-10-{10 + i}", g, {p: {"min": float(m)} for p, m in box(i).items()}) for i, g in enumerate(gs)]
    starts = {(g, p) for g in gs for p in (1, 4)} | {("g4", 5), ("g5", 5), ("g4", 12), ("g5", 12)}
    pool, five = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12}, {1, 2, 5}       # B promoted, D to the bench, E starts again
    base = {1: (5 * 39 + 4 * 39) / 9,                       # his last 5 starts, his last 5 his prior
            2: 20 + 9,                                      # a first start: last 5 + 9
            3: (24 + 4 * 30 + 4 * 28.8) / 9,                # a big bench player keeps his bench minutes (his last 5: 28.8)
            4: 30 - 6,                                      # a regular starter off the bench: last 5 - 6
            5: (2 * 25 + 4 * (19 + 9 * 0.6)) / 6,           # 2 starts; last 5 19, started 2 of 5
            6: (2 * 5 + 4 * 5) / 6, 12: 0.0,                # L: 3 - 6 below 0 counts as 0
            7: 20.0, 8: 20.0, 9: 15.0, 10: 15.0}
    for table, P in ((None, {3: .861, 4: .861, 6: .738, 7: .861, 9: .931}), (RS.RM2_P, {3: .992, 4: .992, 6: .552, 7: .992, 9: .956})):
        P = {1: 1, 2: 1, 5: 1, 12: .738 if table is None else .552, 8: P[7], 10: P[9], **P}
        c = 240 / sum(P[p] * base[p] for p in pool)
        out = RS.role_minutes(prior, starts, pool, five, table)
        assert set(out) == pool and abs(out[5][1] - 19) < 1e-9 and out[12] == (0.0, 3.0)
        for p in pool:
            assert abs(out[p][0] - min(40.0, base[p] * c)) < 1e-9, (table is None, p)
    assert RS.role_minutes(prior, starts, pool, five)[1][0] == 40.0       # capped at 40


def test_projected_minutes_by_role():
    rd, RL = _min_season()
    D = "2026-10-21"
    roster = {str(p): ["MIN", f"Player {p}", "G"] for p in (*range(1, 10), 12)} | {"10": ["WAS", "Player 10", "F"], "13": ["WAS", "P13", "G"]}
    official = {(D, 5): {"status": "Out"}, (D, 3): {"status": "Doubtful"}, (D, 9): {"status": "Available"}}
    lu = {f"{D}|MIN": {"status": "Expected", "starters": [[1, "A", "PG"], [2, "B", "SG"], [4, "D", "SF"], [6, "F", "PF"], [7, "G", "C"]],
                       "inactive": [[8, "H"], [12, "L"]]}}
    starts = {(f"m{i}", p) for i in range(10) for p in (1, 2, 3, 4, 5)}
    games = [{"date_et": D, "home": "MIN", "away": "WAS"}]
    m = RS.projected_minutes(rd, games, official, lu, roster, model="role", starts=starts)[f"{D}|MIN"]
    for table in (None, RS.RM2_P):
        ref = RS.role_minutes(rd.season.before("MIN", D), starts, {1, 2, 4, 6, 7, 9}, {1, 2, 4, 6, 7}, table)
        got = RS.projected_minutes(rd, games, official, lu, roster, model="role", starts=starts, chance_table=table)[f"{D}|MIN"]
        assert {r[0]: (r[2], r[3]) for r in got} == {p: (round(v, 1), round(b, 1)) for p, (v, b) in ref.items()}
    assert [r[2] for r in m] == sorted((r[2] for r in m), reverse=True)


def test_build_carries_projected_minutes(payload):
    e = payload["lineups"][f"{GD}|PHX"]
    # RM2: both start (Allen's first start: his last 5 + 9), two players fill to their 40 cap
    assert e["min"] == [[1, "Devin Booker", 40.0, 35.0, None], [2, "Grayson Allen", 40.0, 26.0, None]]
    assert payload["sources"]["minutes"] == {"model": "RM2", "teams": 2}
    # the projected five by box-score slot: Booker starts at SG every game, so Allen (a G, no starts) takes PG
    assert [s[:3] for s in e["starters"]] == [[2, "Grayson Allen", "PG"], [1, "Devin Booker", "SG"]]


def test_build_uses_rm2(monkeypatch):
    seen = []
    real = RS.projected_minutes
    monkeypatch.setattr(RS, "projected_minutes", lambda *a, **k: seen.append(k) or real(*a, **k))
    built(NOW)
    assert len(seen) == 1 and seen[0]["model"] == "role" and seen[0]["chance_table"] is RS.RM2_P
    assert seen[0]["starts"] and all(isinstance(g, str) and isinstance(p, int) for g, p in seen[0]["starts"])


def test_page_shows_projected_minutes():
    html = UI.page()
    assert "${subs}${back}${ifo}${miss}${ina}${luMins(e, key)}</div>" in html and 'luTeam(t, L[g.date + "|" + t], g.date + "|" + t)' in html
    assert "if (!(e.min || []).length) return \"\";" in html
    assert ('<details class="lmn" data-k="${esc(key)}"${LMN.has(key) ? " open" : ""}><summary>Projected minutes</summary>'
            '<div class="lmw"><table class="lmt">') in html
    # the open lists survive a refresh: a toggle (it does not bubble) is caught on the way down
    assert 'document.addEventListener("toggle", ev => {' in html and "if (d.open) LMN.add(d.dataset.k); else LMN.delete(d.dataset.k); } }, true);" in html
    assert '<tr data-vp="${pid}"${sep ? \' class="lsep"\' : ""}><td>${esc(nameOf(name))}${INJ_S[st] ? `<span class="tg ${INJ_C[st]}">${INJ_S[st]}</span>` : ""}</td>' in html
    assert ".lmt tr.lsep td{border-top:2px solid #5c5c5c}" in html
    assert '<td class="${dv >= 1 ? "up" : dv <= -1 ? "dn" : ""}">${dv >= .05 ? "+" : dv <= -.05 ? "−" : ""}${Math.abs(dv).toFixed(1)}</td>' in html
    assert ".lmt td.up{color:var(--grn)} .lmt td.dn{color:var(--red)}" in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_minutes_list_puts_the_five_first():
    html = UI.page()
    upto = lambda pre, end: html[html.index(pre): html.index(end, html.index(pre))]
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "t.js").write_text("const esc = x => String(x), nameOf = x => x, INJ_S = {Questionable: \"Q\"}, INJ_C = {Questionable: \"tq\"}, LMN = new Set();\n"
                            + upto("function luMins(e, key) {", "// opening and closing glide") + """
const min = [[6, "F", 33, 30, null], [1, "A", 31, 30, null], [9, "J", 24, 20, "Questionable"], [2, "B", 22, 25, null],
             [4, "D", 20, 20, null], [7, "G", 18, 18, null], [8, "H", 6, 8, null]];
const ids = h => [...h.matchAll(/<tr data-vp="(\\d+)"( class="lsep")?/g)].map(m => m[2] ? m[1] + "|" : +m[1]);
const five = [[1, "A", "PG"], [2, "B", "SG"], [4, "D", "SF"], [6, "F", "PF"], [3, "C", "C"]];   // C: out tonight
console.log(JSON.stringify([ids(luMins({starters: five, min}, "k")), ids(luMins({starters: [], min}, "k")), luMins({starters: five, min: []}, "k")]));
""")
    with_five, none, empty = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    assert with_five == [1, 2, 4, 6, "9|", 7, 8]          # the five as the tiles (one out), a line, the bench by minutes
    assert none == [6, 1, 9, 2, 4, 7, 8] and empty == ""   # no five yet: by minutes, no line


def test_minutes_list_glides_open_and_shut():
    html = UI.page()
    assert 'const s = ev.target.closest(".lmn > summary,.log > summary");' in html and "ev.preventDefault();" in html
    assert "if (REDUCED) { d.open = !d.open; return; }" in html
    # from wherever a second tap catches it: the height now and the table's opacity now (shut: 0, though a browser
    # that keeps a closed list's layout still measures it full)
    assert "const h0 = d.open ? w.getBoundingClientRect().height : 0, o0 = d.open ? +getComputedStyle(t).opacity : 0;" in html
    assert 'd._a = [w.animate([{height: h0 + "px"}, {height: "0px"}], {duration: 300, easing: EASE}),' in html
    assert "d._a[0].onfinish = () => { d.open = false; d.classList.remove(\"shut\"); d._a[1].cancel(); d._a = null; };" in html
    assert 'd._a = [w.animate([{height: h0 + "px"}, {height: w.scrollHeight + "px"}], {duration: 380, easing: EASE}),' in html
    assert ".lmw{overflow:hidden}" in html and ".lmn[open]:not(.shut) summary::after{transform:rotate(-135deg) translate(-1.5px,-1.5px)}" in html
    assert "margin-top:4px;transform:rotate(-135deg)" not in html


def test_page_shows_projected_lineups():
    html = UI.page()
    assert 'proj = e.status === "Projected"' in html and '"PROJECTED"' in html and "<b>In for</b>" in html
    assert "const miss = !proj && e.missing.length" in html
    # every five (posted or projected) tags a starter on the report with the Injuries tab's tag: Q / DTD yellow, DOUBT / OUT red
    assert '${INJ_S[st] ? ` <span class="tg ${INJ_C[st]}">${INJ_S[st]}</span>` : ""}' in html and "proj && INJ_S[st]" not in html
    assert ".lus .tg{margin-left:2px}" in html
    # a projected five says why each man is in (STRAIGHT / BACK / FILL-IN), who is back and who starts if a Q sits
    assert "function luWhy(w)" in html and "<b>Back</b>" in html and "<b>If sits</b>" in html and "Last game\\'s five" in html


def test_injury_beneficiaries_open_their_page():
    html = UI.page()
    # every box under an injury is a button: his prop on the slate, else his player page (openPlayer via data-vp)
    assert 'return `<button class="ijb"${p ? ` data-id="${esc(p.id)}"` : ` data-vp="${m.pid}"`}>' in html
    assert 'e.target.closest(".pr[data-id],.ijb[data-id],[data-vp]")' in html


def test_player_page_has_last_seasons_window():
    html = UI.page()
    # 2026 · H2H · L5 · L10 · L20 · 2025: last season's games at the far right ("last" in windowed: every game before this season)
    assert '["l20", "L20"], ["last", String(+D.season.slice(0, 4) - 1)]];' in html
    assert 'if (win === "last") return logs.filter(function (l) { return seasonOf(l.date) !== season; });' in html


def test_matchup_shows_assist_and_rebound_zones_only_for_their_props():
    html = UI.page()
    assert 'const AST_M = new Set(["assists", "pts_ast", "reb_ast", "pra"]), REB_M = new Set(["rebounds", "pts_reb", "reb_ast", "pra"]);' in html
    assert """${AST_M.has(p.market) ? '<div class="shc wg" id="asc"></div>' : ""}${REB_M.has(p.market) ? '<div class="shc wg" id="rbc"></div>' : ""}""" in html
    assert 'if (AST_M.has(p.market)) zoneCard("ast");' in html and 'if (REB_M.has(p.market)) zoneCard("reb");' in html
    assert "getf(`${dir}/${encodeURIComponent(s)}.json?t=${t}`)" in html and 'const pbpLoad = sideJson("pbp", new Map()), rebdLoad = sideJson("rebd", new Map());' in html
    # the shot chart only on props with points or threes in them: none on assists, rebounds or R+A
    assert 'const SHOT_M = new Set(["points", "threes", "pts_reb", "pts_ast", "pra"]);' in html
    assert """${SHOT_M.has(p.market) ? '<div class="shc" id="shc"></div>' : ""}""" in html and "if (SHOT_M.has(p.market)) shotLoad(D.season)" in html
    # the assists and rebounds courts: the shot chart's six zones (one shared drawing; a rebound by its miss's zone), his a
    # game shaded by his share against the league's, or the opponent's allowed a game shaded against the league and ranked;
    # a view switch redraws the court alone, each card keeping its own view
    assert "const zoneMarks = zs =>" in html and html.count("zoneMarks(") == 4 and html.count('<g class="shl">') == 2
    assert "fill: shFill(lt ? (mine[k] / tot - Lk[k] / lt) * 100 : null)" in html and "fill: shFill(la ? (a / la - 1) * 50 : null)" in html
    assert "const a = t[off + k] / t[0], la = Lk[k] / L.gp;" in html and "off = ast ? 1 : 1 + nz, L = j.league, Lk = L[kind];" in html
    assert "sub: ord(1 + all.filter(x => x[off + k] / x[0] < a).length)" in html and "const k = j.zones.indexOf(nm);" in html
    assert 'if (view) { const v = $(".zcv", el);' in html and 'astView: "m", rebView: "m"};' in html and 'vkey = kind + "View"' in html
    # rebounds: free throws (no zone on the court) as a line; the player's rings, 0-3 / 3-6 / 6-10 / 10+ ft from the hoop
    # (docs/rebd), shaded against the players with rebound lines; the defense view's missed threes against the league
    assert "NBA.com tracking · ${r[1]} boards ·" in html                 # the sample: early in a season a ring is a board or two
    # rebounds: the rings in both views, the opponent's from its opponents' rebounds against it (rd.teams; drawn in
    # test_rebound_rings_both_views)
    assert "Off missed free throws: " in html and "extra += r && r[1] ? rebRings(r, rd.avg, def ? rd.teams : null, p.opp)" in html
    assert "const r = rd && (def ? rd.teams && rd.teams[p.opp] : rd.players[String(p.pid)]);" in html and 'RD_FT = ["0–3", "3–6", "6–10", "10+"]' in html
    assert "if (def && t && t.length >= 1 + nz + 2 * Z.length && L.miss) {" in html
    assert "const m3 = x => (x[off + Z.length + 3] + x[off + Z.length + 4] + x[off + Z.length + 5]) / x[0], lg = (L.miss[3] + L.miss[4] + L.miss[5]) / L.gp;" in html
    # a rookie facing a team with few games this season still gets his own season, not last season's blank
    assert "MUP[key] = (t && t[0] >= 10) || (me(j) && !me(q)) ? D.season : prevSeason(D.season);" in html


def test_nba_cup_games_reach_the_page(payload):
    # a test build never fetches: no Cup map unless one is given, and the one given is passed through as is
    assert payload["cup"] == {}
    g0 = payload["players"]["1"]["logs"][0][RS.LOG_COLS.index("gid")]
    assert built(NOW, cup={g0: "West Group B"})["cup"] == {g0: "West Group B"}


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_nba_cup_filter(payload):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    logs = [dict(zip(RS.LOG_COLS, r)) for r in payload["players"]["1"]["logs"]]
    cup = {logs[0]["gid"]: "West Group B", logs[-1]["gid"]: "Quarterfinal", "0062600001": "Championship"}
    (d / "t.js").write_text("""
const C = require('./core.js'), inp = JSON.parse(require('fs').readFileSync(process.argv[2]));
console.log(JSON.stringify([C.filterLogs(inp.logs, {cup: inp.cup}).map(l => l.gid), C.filterLogs(inp.logs, {cup: null}).length,
  C.filterLogs(inp.logs, {cup: inp.cup, home: inp.logs[0].home === 1}).map(l => l.gid), C.filterLogs(inp.logs, {cup: {}}).length]));
""")
    (d / "in.json").write_text(json.dumps({"logs": logs, "cup": cup}))
    only, off, both, none = json.loads(subprocess.run([NODE, str(d / "t.js"), str(d / "in.json")], capture_output=True,
                                                      text=True, check=True, cwd=d).stdout)
    assert only == [logs[0]["gid"], logs[-1]["gid"]]           # his Cup games, oldest first; the final is in no log
    assert off == len(logs) and none == 0
    assert both == [l["gid"] for l in (logs[0], logs[-1]) if l["home"] == logs[0]["home"]]   # with the other filters


def test_nba_cup_toggle_on_the_page():
    html = UI.page()
    # a chip first in the Chart Filters row, for a player with a Cup game, and a Games row in his filter sheet (NBA only)
    assert """if (hasCup(logs)) chips.push(chip('data-k="cup" data-v="true"', `${ICON.cup}NBA Cup`, on("cup", true)));""" in html
    assert 'const hasCup = logs => !!D.cup && logs.some(l => D.cup[l.gid]);' in html
    assert '["cup", "Games", [[null, "All"], [true, "NBA Cup"]]]];' in html
    assert 'SEGS.filter(([k]) => k !== "cup" || hasCup(logs))' in html and "cup: DT.cup, ranges:" in html
    assert "cup: x.cup && D.cup ? D.cup : null," in html and "|| !!DT.cup ||" in html
    # each way it turns on or off (the chip, Clear All, the sheet's Reset and Show) goes through the window rule
    assert html.count("const was = DT.cup;") == 3 and html.count("cupWindow(was);") == 4
    assert '? {win: "l20", cupWin: DT.win} : w;' in html and '{win: DT.win === "l20" ? DT.cupWin : DT.win, cupWin: null}' in html
    assert "const cupWindow = was => Object.assign(DT, cupWin(was, DT.cup));" in html
    # the filter sheet's Show button counts the games in the window the chart will use
    assert "without, dr)), cupWin(DT.cup, dr.cup).win, D.season, p.opp).length;" in html
    # a new player starts with it off; the NFL and NHL keep their own sheet rows (no Cup)
    assert "rest: null, cup: null, cupWin: null, ranges: {}" in html
    for cfg in ("NFL_CFG", "NHL_CFG"):
        i = html.index(f"const {cfg} = {{"); seg = html[html.index("SEGS:", i):html.index("]]]]", html.index("SEGS:", i))]
        assert '"cup"' not in seg
    # a Cup night on the game card
    assert 'D.cup && D.cup[g.gid] ? "Cup" : ""' in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_nba_cup_sort():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    pts = {1: [30, 10, 25, 22, 18], 2: [25, 5, 5], 3: [15, 25, 30], 4: [40, 40], 5: [30]}
    logs = {pid: [{"gid": f"{pid}-{i}", "pts": v} for i, v in enumerate(vs)] for pid, vs in pts.items()}
    cup = {"1-0": "West Group B", "1-2": "West Group B", "1-3": "Quarterfinal", "2-0": "East Group A",
           "3-0": "East Group C", "3-1": "East Group C", "5-0": "Semifinal"}
    props = [{"id": f"p{pid}", "pid": pid, "player": f"P{pid}", "market": "points", "main": 20.5} for pid in (4, 5, 3, 2, 1)]
    props[1]["main"] = None                                     # alt lines only
    (d / "t.js").write_text("""
const C = require('./core.js'), inp = JSON.parse(require('fs').readFileSync(process.argv[2]));
const logsOf = p => inp.logs[p.pid], ids = xs => xs.map(p => p.id);
console.log(JSON.stringify([ids(C.sortProps(inp.props, 'cup', 'desc', logsOf, 'over', '2026-27', 'all', inp.cup)),
  ids(C.sortProps(inp.props, 'cup', 'asc', logsOf, 'over', '2026-27', 'all', inp.cup)),
  ids(C.sortProps(inp.props, 'cup', 'desc', logsOf, 'under', '2026-27', 'all', inp.cup)),
  ids(C.sortProps(inp.props, 'cup', 'desc', logsOf, 'over', '2026-27', 'all', null)),
  inp.props.map(p => C.cupRate(p, logsOf(p), 'over', inp.cup))]));
""")
    (d / "in.json").write_text(json.dumps({"logs": logs, "cup": cup, "props": props}))
    desc, asc, under, nocup, rates = json.loads(subprocess.run([NODE, str(d / "t.js"), str(d / "in.json")], capture_output=True,
                                                               text=True, check=True, cwd=d).stdout)
    # 3 of 3 and 1 of 1 tie at 100%: more Cup games first; 1 of 2 next; no Cup game, or no main line, last
    assert desc == ["p1", "p2", "p3", "p4", "p5"]
    assert asc == ["p3", "p1", "p2", "p4", "p5"]
    assert under == ["p3", "p1", "p2", "p4", "p5"]
    assert nocup == [p["id"] for p in props]                    # no Cup games on file: the order as it came
    assert rates == [None, None, {"n": 2, "rate": 0.5, "avg": 20}, {"n": 1, "rate": 1, "avg": 25},
                     {"n": 3, "rate": 1, "avg": 25.67}]




def test_a_read_waits_out_a_writers_lock(tmp_path, monkeypatch):
    import sqlite3, threading, time
    db = tmp_path / "lines.sqlite"
    w = sqlite3.connect(db, check_same_thread=False)
    w.execute("CREATE TABLE quotes (x)"); w.execute("INSERT INTO quotes VALUES (1)"); w.commit()

    def held(s):                                         # a writer holds the database for s seconds
        w.execute("BEGIN EXCLUSIVE")
        threading.Timer(s, w.commit).start()
    assert RS.RO_WAIT_S >= 30                            # longer than a commit at game time
    monkeypatch.setattr(RS, "RO_WAIT_S", 0.2)
    held(1.0)
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        RS._ro(db).execute("SELECT x FROM quotes").fetchall()
    time.sleep(1.2)
    monkeypatch.setattr(RS, "RO_WAIT_S", 5)
    held(1.0)
    t0 = time.time()
    assert RS._ro(db).execute("SELECT x FROM quotes").fetchall() == [(1,)]
    assert time.time() - t0 >= 0.8


def test_builds_exit_once_the_page_is_written():
    # no interpreter teardown after the write: on the swapping VM it held the build's lock for minutes
    for f in ("nba_research.py", "nfl_research.py", "nhl_research.py"):
        src = (pathlib.Path(__file__).resolve().parent / f).read_text()
        main = src[src.index('if __name__ == "__main__":'):]
        assert main.rstrip().endswith("sys.stdout.flush()\n    os._exit(0)"), f
        assert main.index("write(a.out, pl)") < main.index("print(") < main.index("os._exit(0)"), f

def test_times_on_the_phones_own_clock():
    # tip times follow the phone's zone (Alberta stays on UTC-6 since Nov 2026); no zone is fixed on the page
    html = UI.page()
    assert 'const mt = (s, day) => s ? iso(s).toLocaleString("en-US", Object.assign({hour: "numeric", minute: "2-digit"}' in html
    assert "America/Denver" not in html and "America/Edmonton" not in html

def test_nba_cup_sort_on_the_page():
    html = UI.page()
    # a sort chip while the payload names Cup games; a Cup sort carried to a league without them sorts by L10
    assert '["cup", "NBA Cup hit rate"]' in html
    assert "const cupSort = () => !!D && !!D.cup && Object.keys(D.cup).length > 0;" in html
    assert 'const sortKey = k => k === "value" || (k === "cup" && !cupSort()) ? "hit10" : k;' in html
    assert 'SORTS.filter(([k]) => k !== "cup" || cupSort()).map(' in html
    assert "sortProps(list, sortKey(ST.sort), ST.dir, logsOf, ST.side, D.season, ST.book, D.cup);" in html
    assert "const dr = Object.assign({}, ST, {sort: sortKey(ST.sort)}), teams = {};" in html
    assert "dr.sort, dr.dir, logsOf, dr.side, D.season, dr.book, D.cup).length;" in html
    # sorted by the Cup, each row shows its Cup hit rate where DvP sits, and keeps that row apart from the DvP one
    assert 'const cup = sortKey(ST.sort) === "cup" ? hbox(cupRate(p, logsOf(p), side, D.cup), cs) : null;' in html
    assert '${cup ? `<div><i>CUP</i><b class="${cup.c}">${cup.t}</b></div>` : `<div><i>DvP</i>${dv}</div>`}' in html
    assert '(sortKey(ST.sort) === "cup" ? "|cup" : "")' in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_court_read_stars_his_spots_where_he_does_well_and_the_defense_gives_up():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    Z = lambda sh, me, dd, z: {"sh": sh, "me": me, "d": dd, "z": z}
    cases = {
        # his busiest zone: he shoots over the league there and the defense allows 3 points more, 1.5 errors clear
        "main": [Z(.40, .05, 3, 1.5), Z(.10, .10, 5, 3), Z(.20, -.02, 4, 2), Z(.15, 0, 2, 1), Z(.15, None, 4, 3), Z(0, None, None, None)],
        # the under: his zone where he is under the league and the defense allows less
        "under": [Z(.30, -.03, -3, -2), Z(.50, .02, -3, -2), Z(.20, -.01, 1, .5)],
        # his busiest zone is one the defense locks down, nothing starred
        "warn": [Z(.60, .02, -3, -2), Z(.40, .01, 1, 1)],
        # a star off his busiest zone; the gap is big but inside its noise in the other
        "one": [Z(.50, .02, 1, .5), Z(.30, .01, 2.5, 1.2), Z(.20, .03, 6, .99)],
        "empty": [Z(0, None, 3, 2), Z(0, None, None, None)],
        # his busiest zone looks locked down but the gap is inside its noise: no warning
        "noisy": [Z(.60, .02, -3, -.5), Z(.40, .01, 1, 1)],
    }
    (d / "t.js").write_text("""
const C = require('./core.js'), inp = JSON.parse(require('fs').readFileSync(process.argv[2]));
const out = {}; for (const k in inp) out[k] = C.courtRead(inp[k], k === 'under' ? 'under' : 'over', 2, 1);
out.under_as_over = C.courtRead(inp.under, 'over', 2, 1); out.main_as_under = C.courtRead(inp.main, 'under', 2, 1);
console.log(JSON.stringify(out));
""")
    (d / "in.json").write_text(json.dumps(cases))
    r = json.loads(subprocess.run([NODE, str(d / "t.js"), str(d / "in.json")], capture_output=True, text=True, check=True,
                                  cwd=d).stdout)
    m = r["main"]
    assert m["his"] == [True, False, True, True, True, False]            # 15% of his or more
    # starred: his spot, he's at or over the league, the gap 2+ and 1+ errors (both inclusive); not a zone he rarely
    # uses (z1), not one he shoots under the league in (z2), not one with too few of his shots to judge (z4)
    assert m["star"] == [True, False, False, True, False, False] and m["busiest"] == 0 and m["verdict"] == "main"
    assert m["softest"] == 1                                              # the defense's biggest gap, his or not
    u = r["under"]
    assert u["star"] == [True, False, False] and u["busiest"] == 1 and u["verdict"] == "one"
    assert r["under_as_over"]["star"] == [False, False, False] and r["main_as_under"]["star"] == [False] * 6
    assert r["main_as_under"]["verdict"] == "warn"            # his busiest is soft: a warning for the under
    assert r["warn"]["star"] == [False, False] and r["warn"]["verdict"] == "warn"
    assert r["one"]["star"] == [False, True, False] and r["one"]["verdict"] == "one" and r["one"]["softest"] == 2
    assert r["noisy"]["verdict"] == "none" and r["noisy"]["star"] == [False, False]
    assert r["empty"]["verdict"] == "empty" and r["empty"]["busiest"] is None and r["empty"]["star"] == [False, False]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_court_matchup_marks_his_spots_and_stars():
    html = UI.page()
    line = lambda pre: html[html.index(pre): html.index("\n", html.index(pre))]
    upto = lambda pre, end: html[html.index(pre): html.index(end, html.index(pre))]
    src = "\n".join([line("const esc = s =>"), line("const ord = n =>"), upto("const SH_Z = [", "// each player's shots")])
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "t.js").write_text(src + """
const R = {his: [true, true, false, false, false, true], star: [true, false, false, false, false, false], busiest: 0, softest: 2, verdict: "main"};
const zs = [0, 1, 2, 3, 4, 5].map(k => ({fill: "#111", t: k + "%", sub: "+" + k, subCls: k === 2 ? "up" : "", hi: R.his[k], star: R.star[k]}));
const lines = {verb: "shoots most", soft: k => SH_PLACE[k] + " soft", busy: k => SH_PLACE[k] + " busy"};
console.log(JSON.stringify({svg: zoneMarks(zs), plain: zoneMarks(zs.map(z => ({fill: z.fill, t: z.t, sub: z.sub}))),
  over: courtBox(R, true, "BOS", "Brown", lines, "No shots"), under: courtBox(Object.assign({}, R, {verdict: "warn"}), false, "BOS", "Brown", lines, "x"),
  underMain: courtBox(R, false, "BOS", "Brown", lines, "x"),
  same: courtBox(Object.assign({}, R, {softest: 0}), true, "BOS", "Brown", lines, "x"),
  empty: courtBox({busiest: null, softest: null, verdict: "empty"}, true, "BOS", "Brown", lines, "No shots for Brown in 2026"),
  key: courtKey(false, "BOS", "shots", "small")}));
""")
    o = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    # his spots outlined (over the court's lines), one star by its zone's number, the coloured line under a number
    assert o["svg"].count('class="shhi"') == 3 and o["svg"].index('class="shl"') < o["svg"].index('class="shhi"')
    assert o["svg"].count('class="shst">★<') == 1 and '<text x="0" y="-17" class="shst">' in o["svg"]
    assert 'class="shs up">+2<' in o["svg"] and 'class="shs">+1<' in o["svg"]
    # the other views draw as before: no outlines, no stars
    assert "shhi" not in o["plain"] and "shst" not in o["plain"] and o["plain"].count('class="shs">') == 6
    assert '<div class="frd v-g"><b>★ His main spot is soft for BOS</b>' in o["over"]
    assert "<p><em>BOS gives up the most:</em> mid-range soft</p><p><em>Brown shoots most:</em> the restricted area busy</p>" in o["over"]
    assert '<div class="frd v-r"><b>⚠ His main spot is soft for BOS</b>' in o["under"]       # the under reads it the other way
    assert '<div class="frd v-g"><b>★ BOS defends his main spot well</b>' in o["underMain"]
    assert "shoots most" not in o["same"] and "restricted area soft" in o["same"]   # one line when they're the same zone
    assert '<div class="frd v-n"><b>No shots for Brown in 2026</b></div>' == o["empty"]
    assert "BOS gives up less than avg" in o["key"] and "15%+ of his shots" in o["key"] and "below avg there too" in o["key"]


def test_zone_cards_open_on_the_matchup_view():
    html = UI.page()
    # the shot chart, assists and rebounds open on Matchup; the player and the defense a tap away
    assert 'shView: "m", shSeason: null, shMode: "shots", astView: "m", rebView: "m"};' in html
    assert '${[["m", "Matchup"], ["player", last], ["def", p.opp + " D"]].map(([k, l]) => `<button data-shv="${k}" aria-pressed="${view === k}">' in html
    assert '${[["m", "Matchup"], ["player", esc(lastName(p.player))], ["def", esc(p.opp) + " D"]].map(([k, l]) =>' in html
    assert 'const zv = MUP[vkey] || "m", def = zv === "def", mu = zv === "m", over = ST.side !== "under";' in html
    # draw(fresh, view): its second argument is the redraw-the-court-alone flag, so nothing in it may shadow `view`
    i = html.index("function zoneCard(kind) {"); body = html[i:html.index("\n}\n", i)]
    assert "const draw = (fresh, view) =>" in body and not re.search(r"(const|let|var)\s+view\b", body)
    # the shot chart's star: his FG% against the league's on SH_MIN+ shots, the FG% allowed against the league's over
    # its standard error; the assists' and rebounds': his share against the league's, the allowed a game over a count's
    assert "const SH_MIN = 15, SH_SOFT = 2;" in html and "const R = courtRead(rd, ST.side, SH_SOFT, 1)" in html
    assert "z: ok ? (f - l) / Math.sqrt(l * (1 - l) / opp[k][1]) : null" in html and "me: m && m[1] >= SH_MIN && mf !== null && l !== null ? mf - l : null" in html
    assert "const ZN_SOFT = .15, ZN_Z = 1.5;" in html and "const R = courtRead(rd, ST.side, ZN_SOFT, ZN_Z)" in html
    assert "z: ok && la ? (t[off + k] - la * t[0]) / Math.sqrt(la * t[0]) : null" in html and "me: tot && lt ? sh - Lk[k] / lt : null" in html
    # the shading follows the side shown (green: good for it), as the NFL field
    assert "fill: shFill(z.d === null ? null : over ? z.d : -z.d)" in html and "fill: shFill(z.d === null ? null : (over ? z.d : -z.d) * 50)" in html
    assert "var COURT_HOT = .15;" in html


def test_wowy_moves_from_where_it_is():
    """A tap in WOWY rewrites the tab in place (its pills slide, its rows glide), never the whole tab anew; a slower
    team's file never lands over a later tap; the On/off link draws WOWY under the page before the page leaves."""
    html = UI.page()
    v = html[html.index("function wowyView("): html.index("function bindTop(")]
    assert "if (first) el.innerHTML = html; else morph(el, html);" in v and "n !== WOWY_N" in v and "wl.innerHTML = `" not in v
    assert "slide(rl, first ||" in v and v.count("innerHTML = ") == 3      # no games, the first draw, no lineups
    assert '<span class="pill2"></span><button data-wn=' in v
    go = html[html.index("function toWowy("): html.index("function wowyLoad(")]
    assert go.index("render()") < go.index("history.go(")


def test_the_line_number_fits_above_the_line():
    """The line over every bar sits at the plot's top edge T: its number (baseline 5.2 above it, digits about 11 tall)
    must fit under the chart's own top, which cuts it off."""
    import re
    html = UI.page()
    top = float(re.search(r"T = ([\d.]+), B = T \+ 144\.6", html)[1])
    up = float(re.search(r'class="lx" x="0" y="-([\d.]+)"', html)[1])
    assert top - up >= 11.5
    assert ".c2w{position:relative;margin-top:1px;" in html      # the room comes out of the gap above: the bars stay put


def test_dvp_is_by_the_spot_he_plays_tonight():
    """Stephon Castle, 2026-12-25: 15 of 31 starts at SF, the last ones at PG, projected at PG: ranked as a point guard."""
    m = MU.connect(pathlib.Path(tempfile.mkdtemp()) / "m.sqlite")
    ast_by = {"NYK": {"PG": 9, "SG": 1, "SF": 1}, "BOS": {"PG": 2, "SG": 8, "SF": 5}, "SAS": {"PG": 5, "SG": 4, "SF": 9}}   # allowed
    days = [f"2026-11-{d:02d}" for d in range(1, 13)]
    for i, d in enumerate(days):
        for j, (home, away) in enumerate((("NYK", "BOS"), ("BOS", "SAS"), ("SAS", "NYK"))):
            gid = f"{i}-{j}"
            m.execute("INSERT INTO games (gid, season, date, home, away, home_pts, away_pts) VALUES (?, '2026-27', ?, ?, ?, 100, 100)", (gid, d, home, away))
            for t, o in ((home, away), (away, home)):
                m.execute("INSERT INTO team_games (gid, team, opp, fga, fta, oreb, tov) VALUES (?, ?, ?, 88, 20, 10, 13)", (gid, t, o))
                for k, spot in enumerate(("PG", "SG", "SF")):
                    m.execute("INSERT INTO player_games (gid, team, pid, pos, starter, min, pts, reb, ast) VALUES (?, ?, ?, ?, 1, 30, 10, 5, ?)",
                              (gid, t, 100 + 10 * list(ast_by).index(t) + k, spot, ast_by[o][spot]))
    for i in range(12):                                     # him: seven starts at SF, then five at PG; a bench man: none
        for pid, st_, pos in ((7, 1, "SF" if i < 7 else "PG"), (8, 0, "")):
            m.execute("INSERT INTO player_games (gid, team, pid, pos, starter, min, pts, reb, ast) VALUES (?, 'SAS', ?, ?, ?, 0, 0, 0, 0)", (f"{i}-2", pid, pos, st_))
    m.commit()
    S = MU.Season(m, "2026-27", index_pos={8: "G"})
    assert S.group(7, "2026-12-25") == "F" and S.spot(7, "2026-12-25") == "PG" and S.spot(7, "2026-11-06") == "SF"
    assert S.spot(8, "2026-12-25") is None and S.spot(7, "2026-11-01") is None
    rt = RS.rank_tables(S, m, "2026-12-25")
    # every market has a DvP rank: threes by the exact spot; double-doubles by the broad group (too few to a spot)
    assert all(set(v) == set(RS.MARKETS) for v in rt["dvp"].values())
    assert rt["dvp"]["PG"]["double_double"] == rt["dvp"]["G"]["double_double"] == rt["dvp"]["SG"]["double_double"]
    assert set(MU.STATS) == {"pts", "reb", "ast", "pra", "pts_reb", "pts_ast", "reb_ast"}              # the projection's own
    m.execute("UPDATE player_games SET fg3m = 5 WHERE pos = 'PG' AND team = 'BOS'"), m.commit()
    r3 = RS.rank_tables(MU.Season(m, "2026-27", index_pos={8: "G"}), m, "2026-12-25")["dvp"]
    assert r3["PG"]["threes"]["BOS"] < max(r3["PG"]["threes"].values()) and r3["PG"]["assists"] == rt["dvp"]["PG"]["assists"]
    pr = RS.pace_ranks(S, "2026-12-25")
    assert set(pr) == {"BOS", "SAS", "NYK"} and min(pr.values()) == 1 and RS.pace_ranks(None, "2026-12-25") == {}
    import nba_pace
    assert nba_pace.tables(m)["2026-27"] == pr and nba_pace.tables(m)["2025-26"] == {}          # the Beta page's file
    assert rt["dvp"]["PG"]["assists"] == {"BOS": 1, "SAS": 2, "NYK": 3} and rt["dvp"]["SG"]["assists"] == {"NYK": 1, "SAS": 2, "BOS": 3}
    assert set(rt["dvp"]) == {"G", "F", "C", "PG", "SG", "SF", "PF"}
    gmap, prop = {"g": {"date_et": "2026-12-25"}}, lambda pid, mk="assists": {"gid": "g", "pid": pid, "team": "SAS", "opp": "NYK", "market": mk, "ctx": {"group": "F", "dvp_rank": 99}}
    lu = lambda spot: {"2026-12-25|SAS": {"starters": [[7, "Stephon Castle", spot, None]]}}
    for five, spot, rank in ((lu("SG"), "SG", 1), ({}, "PG", 3)):          # tonight's lineup first; without one, his last starts
        p, dd_, bench = prop(7), prop(7, "double_double"), prop(8)
        RS.tonight_spots([p, dd_, bench], gmap, five, {"2026-12-25": rt}, S, None)
        assert (p["ctx"]["group"], p["ctx"]["dvp_rank"]) == (spot, rank)
        assert dd_["ctx"] == {"group": spot, "dvp_rank": rt["dvp"]["G"]["double_double"]["NYK"]} and bench["ctx"] == {"group": "F", "dvp_rank": 99}   # never started: as he was
    html = UI.page()
    # a tap on the rail redraws the card for that position, not the table alone
    assert '$("#mpk", mp).innerHTML = muCard(); vsTable();' in html and "const p = muAs(MUP.p)" in html and '<div id="mpk">${muCard()}</div>' in html
    assert 'PG: "point guards"' in html and '[["PG", "PG"], ["SG", "SG"], ["SF", "SF"], ["PF", "PF"], ["C", "C"]];' in html


def test_recent_games_vs_the_five_positions():
    html = UI.page()
    # NBA: the five positions (box-score starting slots, nba_vs); the list opens on his own, else the first in his group
    assert 'let VS_GRP = [["PG", "Point Guards"], ["SG", "Shooting Guards"], ["SF", "Small Forwards"], ["PF", "Power Forwards"], ["C", "Centers"]];' in html
    assert "MUP = {p: p, grp: vsOwn(p.ctx || {})," in html
    # its button shows the letters (PF) so the stat's button still fits on a phone; the list has the names
    assert '<span>Recent Games</span>${dd("mkt", TAB_ORDER.map(m => [m, NAME[m]]), MUP.mkt)}' in html
    assert html.count("const dd = (k, opts, cur) =>") == 3 and 'SPORT === "nba" ? k : n' in html   # the stat's button; the positions are a rail, by letters in the NBA
    assert '$("span", sel.parentNode).textContent = sel.options[sel.selectedIndex].text;' in html
    assert ('const vsOwn = c => VS_GRP.some(g => g[0] === c.group) ? c.group : VS_GRP.some(g => g[0] === c.pos) ? c.pos : c.group === "G" || c.group === "F" ? c.group\n'
            "  : ((c.group && VS_GRP.find(g => MU_GROUP(g[0]) === c.group)) || VS_GRP[0])[0];") in html
    # the NFL and the NHL keep their groups
    assert 'VS_GRP: [["QB", "QBs"], ["RB", "RBs"], ["WR", "WRs"], ["TE", "TEs"]],' in html
    assert 'VS_GRP: [["C", "Centers"], ["W", "Wingers"], ["D", "Defensemen"], ["G", "Goalies"]],' in html


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_vs_own_position():
    html = UI.page()
    line = lambda pre: html[html.index(pre): html.index("\n", html.index(pre))]
    upto = lambda pre, end: html[html.index(pre): html.index(end, html.index(pre))]
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "t.js").write_text("\n".join([line("let MU_GROUP = pos =>"), upto("let VS_GRP = [", "const initialName")]) + """
const nhl = [["C", "Centers"], ["W", "Wingers"], ["D", "Defensemen"], ["G", "Goalies"]];
const a = [{pos: "SG", group: "G"}, {pos: "SG", group: "PG"}, {pos: "G", group: "G"}, {group: "F"}, {group: "C"}, {}].map(vsOwn);
VS_GRP = nhl; MU_GROUP = pos => ({C: "C", L: "W", R: "W", D: "D", G: "G"})[pos];
console.log(JSON.stringify([a, [{pos: "L", group: "W"}, {pos: "D", group: "D"}, {}].map(vsOwn)]));
""")
    nba, nhl = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True).stdout)
    assert nba == ["SG", "PG", "G", "F", "C", "PG"]        # his spot tonight first; never started: the broad group, both spots
    assert nhl == ["W", "D", "C"]                          # the NHL's groups as before


def test_injury_news_text_and_history(tmp_path):
    import datetime as dt
    import sqlite3
    db = tmp_path / "n.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE snapshots (mark, published_at, game_date, matchup, team, pid, player, status, reason)")
    c.execute("CREATE TABLE news_items (source, item_id, detected_at, player, pid, team, game_date, status, headline, "
              "body, provenance, seeded)")
    c.executemany("INSERT INTO snapshots VALUES (?,?,?,?,?,?,?,?,?)", [
        ("a", "2026-12-14T18:30:00+00:00", "2026-12-14", "", "LAL", 7, "X", "Questionable", "Injury/Illness - Calf"),
        ("b", "2026-12-14T21:00:00+00:00", "2026-12-14", "", "LAL", 7, "X", "Questionable", "Injury/Illness - Calf"),
        ("c", "2026-12-14T23:00:00+00:00", "2026-12-14", "", "LAL", 7, "X", "Out", "Injury/Illness - Calf"),
        ("c", "2026-12-14T23:00:00+00:00", "2026-12-13", "", "LAL", 7, "X", "Out", "other night")])
    c.executemany("INSERT INTO news_items VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [
        ("bsky", "1", "2026-12-14T23:05:00+00:00", "X", 7, None, None, "out", "",
         "X (calf) ruled out Monday https://t.co/z  #FantasyBasketball #NBA", "bsky:ethosfantasynba.bsky.social", 0),
        ("x", "2", "2026-12-14T23:04:00+00:00", "X", 7, None, None, "out", "", "X (calf) ruled out Monday", "x", 0),
        ("x", "3", "2026-11-01T00:00:00+00:00", "X", 7, None, None, "out", "", "too old", "x", 0),
        ("bsky", "4", "2026-12-14T20:00:00+00:00", "Y", 8, None, None, "other", "", "not him", "bsky:a.bsky.social", 0)])
    c.commit()
    rep = {"2026-12-14|LAL": {"players": [{"pid": 7, "name": "X"}]}}
    RS.injury_news(c, rep, dt.datetime(2026, 12, 15, tzinfo=dt.timezone.utc))
    e = rep["2026-12-14|LAL"]["players"][0]
    assert [h[1] for h in e["hist"]] == ["Questionable", "Out"]          # changes only, that night only
    assert e["news"] == [["2026-12-14T23:05:00+00:00", "@ethosfantasynba", "X (calf) ruled out Monday"]]   # repeat + old dropped
    assert RS.injury_news(None, rep, dt.datetime.now(dt.timezone.utc)) is None


def test_carried_report_until_the_team_files(tmp_path):
    import sqlite3
    db = tmp_path / "n.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE snapshots (mark, published_at, game_date, matchup, team, pid, player, status, reason)")
    c.executemany("INSERT INTO snapshots VALUES (?,?,?,?,?,?,?,?,?)", [
        ("m1", "2026-12-13T20:00:00+00:00", "2026-12-13", "", "DET", 1, "Cade", "Questionable", "Knee"),
        ("m2", "2026-12-14T04:45:00+00:00", "2026-12-13", "", "DET", 1, "Cade", "Out", "Injury/Illness - Knee 7:00 (ET)"),
        ("m2", "2026-12-14T04:45:00+00:00", "2026-12-13", "", "DET", 2, "Duren", "Out", "Hamstring"),
        ("m3", "2026-12-14T08:00:00+00:00", "2026-12-14", "", "BOS", 3, "Brown", "Out", "Hamstring"),
        ("m3", "2026-12-14T08:00:00+00:00", "2026-12-01", "", "NYK", 4, "Old", "Out", "too old")])
    c.commit()
    listed = {("2026-12-14", "BOS"): True}
    got = RS.carried_reports(c, [("2026-12-14", "DET"), ("2026-12-14", "BOS"), ("2026-12-14", "NYK")], listed)
    assert set(got) == {("2026-12-14", "DET")}                     # BOS filed; NYK's last report is past CARRY_DAYS
    gd, pub, rows = got[("2026-12-14", "DET")]
    assert gd == "2026-12-13" and pub.startswith("2026-12-14T04:45")      # the latest report for its last game
    assert {p: s["status"] for p, s in rows} == {1: "Out", 2: "Out"}
    assert rows[0][1]["reason"] == "Injury/Illness - Knee" and rows[0][1]["carried"] == "2026-12-13"
    assert RS.carried_reports(None, [("2026-12-14", "DET")], {}) == {}


def test_projected_lineups_last_game_back_and_if_out():
    # SAC: A B C D E started 8 games; then E sat 2 (F started), the coach kept F in for the last game too, E on the bench
    box = lambda i, five, bench: (f"s{i}", f"2026-11-{10 + i}", "2026-27",
                                  {**{p: (1, 32.0) for p in five}, **{p: (0, m) for p, m in bench.items()}})
    rows = [box(i, [1, 2, 3, 4, 5], {6: 15.0, 7: 10.0}) for i in range(8)]
    rows += [box(8, [1, 2, 3, 4, 6], {7: 20.0}), box(9, [1, 2, 3, 4, 6], {7: 20.0}), box(10, [1, 2, 3, 4, 6], {5: 22.0, 7: 9.0})]
    roster = {str(p): ["SAC", f"P{p} X", "G" if p in (1, 4) else "C" if p == 3 else "F"] for p in range(1, 8)}
    D = "2026-11-30"
    games = [{"date_et": D, "home": "SAC", "away": "UTA"}]
    e = RS.projected_lineups(games, {"SAC": rows}, {}, roster, {})[f"{D}|SAC"]
    # the usual five (E started 8 of the last 10) would say E; the last game's five says F, and F started
    assert sorted(s[0] for s in e["starters"]) == [1, 2, 3, 4, 6]
    assert e["why"]["6"] == ["streak", 3] and e["why"]["1"] == ["streak", 11] and e["back"] == []
    # B missed the last game (not on the report tonight): a regular back, in for the newest starter (F)
    rows2 = rows[:-1] + [box(10, [1, 3, 4, 6, 5], {7: 20.0})]
    e2 = RS.projected_lineups(games, {"SAC": rows2}, {}, roster, {})[f"{D}|SAC"]
    assert sorted(s[0] for s in e2["starters"]) == [1, 2, 3, 4, 5] and e2["back"] == [[2, 1]] and e2["why"]["2"] == ["back", 1]
    # A Out: the fill-in is the projection's pick; D Questionable: who starts if he sits
    off = {(D, 1): {"status": "Out"}, (D, 4): {"status": "Questionable"}}
    e3 = RS.projected_lineups(games, {"SAC": rows}, off, roster, {})[f"{D}|SAC"]
    five3 = [s[0] for s in e3["starters"]]
    assert 1 not in five3 and 4 in five3 and len(five3) == 5
    fill = [p for p in five3 if e3["why"][str(p)] == ["in"]]
    assert len(fill) == 1 and [x[0] for x in e3["ifout"]] == [4] and e3["ifout"][0][1] not in five3
    # an Expected NBA.com five with an Out starter: he gives way to the projection's pick
    lu = {f"{D}|SAC": {"status": "Expected", "starters": [[1, "P1 X", "PG", None], [4, "P4 X", "SG", None], [2, "P2 X", "SF", None],
                                                          [6, "P6 X", "PF", None], [3, "P3 X", "C", None]]}}
    RS.swap_out_expected(lu, {"SAC": rows}, off, roster)
    assert {s[0] for s in lu[f"{D}|SAC"]["starters"]} == {fill[0], 4, 2, 6, 3} and lu[f"{D}|SAC"]["subs"] == [[fill[0], 1, "P1 X"]]


def _guard_out(started=()):
    """BOS, 10 games: 1 PG, 2 SG, 3 SF, 4 PF, 5 C start; 6 a backup big (26 min), 7 a backup guard (18), 8 a wing (12).
    started: {game: who started for 2, who sat it}. Tonight 2 (the SG) is Out."""
    rows = []
    for i in range(10):
        box = {p: (1, 32.0) for p in (1, 2, 3, 4, 5)}
        box.update({6: (0, 26.0), 7: (0, 18.0), 8: (0, 12.0)})
        if i in dict(started):
            del box[2]
            box[dict(started)[i]] = (1, 28.0)
        rows.append((f"g{i}", f"2026-11-{10 + i}", "2026-27", box))
    roster = {str(p): ["BOS", f"P{p} X", x] for p, x in zip(range(1, 9), ("G", "G", "F", "F", "C", "C", "G", "F"))}
    slots = {p: {s: [10, 0]} for p, s in zip((1, 2, 3, 4, 5), RS.SLOTS)}
    D = "2026-11-30"
    return D, [{"date_et": D, "home": "BOS", "away": "UTA"}], {"BOS": rows}, {(D, 2): {"status": "Out"}}, roster, slots


def test_a_guard_out_is_not_replaced_by_the_backup_center():
    D, games, boxes, off, roster, slots = _guard_out()
    e = RS.projected_lineups(games, boxes, off, roster, {}, slots)[f"{D}|BOS"]
    # the backup center plays the most of the bench, but the backup guard starts, at guard
    assert e["subs"] == [[7, 2, "P2 X"]] and {s[0]: s[2] for s in e["starters"]}[7] in ("PG", "SG")
    # who the coach started the last times he sat decides between players who fit: here the wing, over the guard
    D, games, boxes, off, roster, slots = _guard_out({4: 8, 5: 8, 7: 8})
    assert RS.projected_lineups(games, boxes, off, roster, {}, slots)[f"{D}|BOS"]["subs"] == [[8, 2, "P2 X"]]
    # a big who has already started without him this season may again (some coaches do go big)
    D, games, boxes, off, roster, slots = _guard_out({4: 6, 5: 6, 6: 6, 7: 6, 8: 6})
    assert RS.projected_lineups(games, boxes, off, roster, {}, slots)[f"{D}|BOS"]["subs"] == [[6, 2, "P2 X"]]
    # ...but not when tonight's center sat those nights too: he was in for the center
    for b in boxes["BOS"][4:9]:
        b[3][5] = (0, 0.0)
    assert RS.projected_lineups(games, boxes, off, roster, {}, slots)[f"{D}|BOS"]["subs"] != [[6, 2, "P2 X"]]
    # a big out: the backup center, not the guard
    D, games, boxes, off, roster, slots = _guard_out()
    assert RS.projected_lineups(games, boxes, {(D, 5): {"status": "Out"}}, roster, {}, slots)[f"{D}|BOS"]["subs"] == [[6, 5, "P5 X"]]


def test_expected_five_never_shows_a_big_at_the_missing_guards_slot():
    D, games, boxes, off, roster, slots = _guard_out({4: 6, 5: 6, 6: 6, 7: 6, 8: 6})
    posted = lambda: {f"{D}|BOS": {"status": "Expected", "starters": [[p, f"P{p} X", s, None] for p, s in zip((1, 2, 3, 4, 5), RS.SLOTS)]}}
    lu = posted()
    RS.swap_out_expected(lu, boxes, off, roster, slots)
    at = {s[0]: s[2] for s in lu[f"{D}|BOS"]["starters"]}
    assert len(at) == 5 and at[6] in ("PF", "C") and sorted(at.values()) == sorted(RS.SLOTS)   # the wings slide down
    # a guard for a guard takes his slot and nobody moves; a Confirmed five is left alone
    D, games, boxes, off, roster, slots = _guard_out()
    lu = posted()
    RS.swap_out_expected(lu, boxes, off, roster, slots)
    assert [s[:3:2] for s in lu[f"{D}|BOS"]["starters"]] == [[1, "PG"], [7, "SG"], [3, "SF"], [4, "PF"], [5, "C"]]
    lu = posted()
    lu[f"{D}|BOS"]["status"] = "Confirmed"
    RS.swap_out_expected(lu, boxes, off, roster, slots)
    assert [s[0] for s in lu[f"{D}|BOS"]["starters"]] == [1, 2, 3, 4, 5]


def test_a_forward_back_does_not_bench_the_only_center():
    # PHI: 5 (C) is out, 6 (the backup center, 4 starts) has started without him; 4 (PF) missed the last game and 8, a
    # wing with 6 starts, started for him. 4 is back: 8 sits, not 6, and 6 is the one noted as in for 5
    rows = []
    for i in range(14):
        on = [1, 2, 3, 4, 5] if i < 5 else [1, 2, 8, 4, 5] if i < 10 else [1, 2, 3, 4, 6] if i < 13 else [1, 2, 3, 8, 6]
        rows.append((f"p{i}", f"2026-11-{10 + i}", "2026-27", {p: (1, 30.0) for p in on}))
    roster = {str(p): ["PHI", f"P{p} X", x] for p, x in zip((1, 2, 3, 4, 5, 6, 8), ("G", "G", "F", "F", "C", "C", "F"))}
    slots = {1: {"PG": [14, 0]}, 2: {"SG": [14, 0]}, 3: {"SF": [9, 0]}, 4: {"PF": [13, 0]}, 5: {"C": [10, 0]},
             6: {"C": [4, 0]}, 8: {"SF": [5, 0], "PF": [1, 0]}}
    D = "2026-11-30"
    e = RS.projected_lineups([{"date_et": D, "home": "PHI", "away": "UTA"}], {"PHI": rows}, {(D, 5): {"status": "Out"}},
                             roster, {}, slots)[f"{D}|PHI"]
    assert [s[:3:2] for s in e["starters"]] == [[1, "PG"], [2, "SG"], [3, "SF"], [4, "PF"], [6, "C"]]
    assert e["back"] == [[4, 1]] and e["subs"] == [[6, 5, "P5 X"]]


def test_fill_in_makes_five_when_short():
    D, games, boxes, off, roster, slots = _guard_out()
    out = {(D, p): {"status": "Out"} for p in (1, 2, 5)}
    e = RS.projected_lineups(games, boxes, out, roster, {}, slots)[f"{D}|BOS"]
    assert sorted(s[0] for s in e["starters"]) == [3, 4, 6, 7, 8]           # exactly the three left
    out.update({(D, p): {"status": "Out"} for p in (7, 8)})
    assert len(RS.projected_lineups(games, boxes, out, roster, {}, slots)[f"{D}|BOS"]["starters"]) == 3   # nobody made up


def test_two_regulars_back_the_same_night_both_start():
    box = lambda i, five: (f"t{i}", f"2026-11-{10 + i}", "2026-27", {p: (1, 30.0) for p in five})
    rows = [box(i, [1, 2, 3, 4, 5]) for i in range(6)] + [box(6, [1, 2, 3, 8, 9])]     # 4 and 5 sat, 8 and 9 started
    roster = {str(p): ["MIN", f"P{p} X", "F"] for p in (1, 2, 3, 4, 5, 8, 9)}
    D = "2026-11-30"
    e = RS.projected_lineups([{"date_et": D, "home": "MIN", "away": "UTA"}], {"MIN": rows}, {}, roster, {})[f"{D}|MIN"]
    assert sorted(s[0] for s in e["starters"]) == [1, 2, 3, 4, 5] and sorted(x[0] for x in e["back"]) == [4, 5]
