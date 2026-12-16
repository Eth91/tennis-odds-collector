"""The Big Games tab (nba_research.big_games and nba_research_ui's bigRungs / bigRender): which last games count, games
back from an absence, who is left out, what each entry carries, the payload, the ladder's rungs and the page."""
import datetime as dt
import inspect
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nba_matchup as MU
import nba_research as RS
import nba_research_ui as UI
from test_nba_research import GD, NOW, built

NODE = shutil.which("node")
SEASONS = ("2025-26", "2026-27")


# ── the rule ─────────────────────────────────────────────────────────────────
def test_is_big_against_his_average():
    base = [4, 6] * 10                                           # average 5, SD 1
    assert RS.is_big(9, base, 4) == (5.0, 1.0, 4.0)              # 4 over, 4 SD
    assert RS.is_big(8, base, 4) is None                         # 3 SD, but only 3 over
    wide = [0, 10] * 10                                          # average 5, SD 5: the bar is 15
    assert RS.is_big(14, wide, 4) is None and RS.is_big(15, wide, 4) == (5.0, 5.0, 2.0)
    assert RS.is_big(9, base[:9], 4) is None and RS.is_big(9, base[:10], 4)      # 10 games or more
    assert RS.is_big(None, base, 4) is None


def test_is_big_against_his_line():
    wide = [0, 10] * 10                                          # 2 SD asks for 15
    assert RS.is_big(10, wide, 4, 4.5) == (5.0, 5.0, 1.0)        # double 4.5 and 5.5 over it
    assert RS.is_big(10, wide, 4, 5.5) is None                   # under double
    assert RS.is_big(5, wide, 4, 1.5) is None                    # double 1.5, but only 3.5 over it
    assert RS.is_big(10, wide, 4, None) is None and RS.is_big(10, wide, 4, 0) is None
    assert RS.is_big(10, wide[:9], 4, 4.5) is None               # the line does not lift the 10 games
    assert RS.is_big(9, [5] * 10, 4) == (5.0, 0.0, 9.9)          # never varies: z is the cap
    assert RS.is_big(60, [4, 6] * 10, 4)[2] == 9.9


def test_nurkic_is_why_the_line_counts():
    """11/27: 11 assists just clears the 2 SD bar (10.86). The 10 the user remembered does not, but it doubles a 3.5."""
    base = [4.83 - 3.02, 4.83 + 3.02] * 20
    assert RS.is_big(11, base, 4) and RS.is_big(10, base, 4) is None and RS.is_big(10, base, 4, 3.5)


# ── a league of its own ──────────────────────────────────────────────────────
class League:
    """AAA plays every other day from 2026-11-01 (20 games), its last on 2026-12-09; the slate is AAA v BBB on 12-10."""
    def __init__(self):
        self.m = MU.connect(pathlib.Path(tempfile.mkdtemp()) / "m.sqlite")
        self.days = [(dt.date(2026, 11, 1) + dt.timedelta(days=2 * i)).isoformat() for i in range(20)]
        for i, d in enumerate(self.days):
            self.m.execute("INSERT INTO games (gid, season, date, home, away, home_pts, away_pts) VALUES (?,?,?,?,?,?,?)",
                           (f"A{i:02d}", "2026-27", d, "AAA" if i % 2 else "CCC", "CCC" if i % 2 else "AAA", 100, 90))
        self.roster, self.official, self.live = {}, {}, {}
        self.slate = [{"gid": "N1", "date_et": "2026-12-10", "utc": "2026-12-11T00:00:00Z", "home": "AAA", "away": "BBB"}]
        self.cand, self.closes = list(self.slate), {}

    def player(self, pid, ast, games=range(20), mins=25, start=0, team="AAA", last_start=None, last_min=None, fga=10):
        """ast: one number a game, or (usual, last game's)."""
        games = list(games)
        for n, i in enumerate(games):
            end = n == len(games) - 1
            a = ast[1] if end else ast[0] + (n % 2)              # usual, usual + 1, ...: SD .5
            mn = last_min if end and last_min is not None else mins
            st = last_start if end and last_start is not None else start
            self.m.execute("INSERT INTO player_games (gid, team, pid, pos, starter, min, pts, reb, ast, fg3m, fga, fg3a, fta, tov) "
                           "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (f"A{i:02d}", team, pid, "", st, mn, 10, 5, a, 0, fga + (8 if end else 0), 0, 0, 0))
        self.roster[str(pid)] = [team, f"Player {pid}", "G"]

    def run(self, **kw):
        a = dict(slate=self.slate, cand=self.cand, live=self.live, roster=self.roster, official=self.official,
                 seasons=SEASONS, closes=self.closes)
        a.update(kw)
        return RS.big_games(self.m, **a)


def test_entry():
    L = League()
    L.player(1, (4, 11), last_start=1, last_min=33)
    L.closes = {"A19": {"1|assists": [4.5, 1.71, "fd"]}}
    e, = L.run()
    assert (e["pid"], e["name"], e["team"], e["gid"], e["date"], e["market"]) == (1, "Player 1", "AAA", "N1", "2026-12-10", "assists")
    assert e["x"] == 11 and e["avg"] == 4.5 and e["z"] == 9.9
    assert e["last"] == ["2026-12-09", "A19", "CCC", 1] and len(e["l5"]) == 5 and e["l5"][-1] == 11 and max(e["l5"][:4]) == 5
    assert e["min"] == 33 and e["min_avg"] == 25.0               # the big game is not in his average
    assert e["start"] is True and e["back"] is None and e["was"] == [4.5, 1.71]
    assert e["vol"] is None                                      # no tracking for the game


def test_points_carry_their_shots():
    L = League()
    L.player(1, (4, 5))
    L.m.execute("UPDATE player_games SET pts = 40 WHERE gid = 'A19' AND pid = 1")
    e, = L.run()
    assert e["market"] == "points" and e["x"] == 40 and e["vol"] == [18, 10.0] and e["start"] is False and e["was"] is None


def test_not_a_new_starter_if_he_started_before():
    L = League()
    L.player(1, (4, 11), start=1)
    assert L.run()[0]["start"] is False


def test_left_out():
    def one(**kw):
        L = League()
        L.player(1, (4, 11), **kw)
        return L
    assert len(one().run()) == 1
    assert one(last_min=9.9).run() == [] and len(one(last_min=10).run()) == 1     # 10 minutes in the big game
    assert one(games=range(9)).run() == []                       # too few games (and too long ago)
    L = one()
    for status, n in (("Out", 0), ("Questionable", 1), ("Doubtful", 1)):
        L.official = {("2026-12-10", 1): {"status": status}}
        assert len(L.run()) == n, status
    L.official = {("2026-12-08", 1): {"status": "Out"}}          # another day's report
    assert len(L.run()) == 1
    for day, n in (("2026-12-19", 1), ("2026-12-20", 0)):        # the next game within 10 days
        L = one()
        L.slate = L.cand = [dict(L.slate[0], date_et=day)]
        assert len(L.run()) == n, day
    L = one()
    L.roster["1"][0] = "ZZZ"                                     # his team is not on the slate
    assert L.run() == []
    assert RS.big_games(None, L.slate, L.cand, {}, L.roster, {}, SEASONS) == [] and L.run(slate=[]) == []


def test_waits_for_last_nights_box_score():
    L = League()
    L.player(1, (4, 11))
    last = {"gid": "L1", "date_et": "2026-12-09", "utc": "2026-12-10T00:00:00Z", "home": "CCC", "away": "AAA"}
    L.cand, L.live = [last] + L.slate, {"L1": {"state": "final"}}
    assert L.run() == []                                         # final, not in the box scores: his last game isn't known
    L.live = {"L1": {"state": "postponed"}}
    assert len(L.run()) == 1
    L.live = {"L1": {"state": "final"}}
    L.m.execute("INSERT INTO games (gid, season, date, home, away, home_pts, away_pts) VALUES ('L1','2026-27','2026-12-09','CCC','AAA',99,98)")
    assert len(L.run()) == 1


def test_next_game_is_his_teams_first_still_to_come():
    L = League()
    L.player(1, (4, 11))
    a, b = dict(L.slate[0], gid="N1"), dict(L.slate[0], gid="N2", date_et="2026-12-11", utc="2026-12-12T00:00:00Z")
    L.slate = L.cand = [b, a]                                    # not in time order
    assert L.run()[0]["gid"] == "N1"
    L.live = {"N1": {"state": "postponed"}}
    assert (L.run()[0]["gid"], L.run()[0]["date"]) == ("N2", "2026-12-11")


def test_order_is_most_unusual_first():
    L = League()
    for pid, x in ((3, 11), (1, 11), (2, 11)):
        L.player(pid, (4, x))
    assert [e["pid"] for e in L.run()] == [1, 2, 3]              # all at the cap: by player
    L = League()
    L.player(1, (4, 9))                                          # 19 games before it, ten 4s and nine 5s: avg 4.474, SD .499
    L.player(2, (4, 11))
    L.closes = {"A19": {"1|assists": [1.5, 1.8, "fd"]}}          # a bigger jump on his line does not move him up
    assert [(e["pid"], e["z"]) for e in L.run()] == [(2, 9.9), (1, 9.07)]


# ── games back ───────────────────────────────────────────────────────────────
def test_games_back():
    L = League()
    d = L.days
    rows = lambda idx: [(d[i], "AAA") for i in idx]
    assert RS.games_back(L.m, rows([0, 1, 2, 3])) is None        # never out
    assert RS.games_back(L.m, rows([0, 1, 9])) == (1, 16)        # out games 2-8
    assert RS.games_back(L.m, rows([0, 1, 9, 10])) == (2, 16) and RS.games_back(L.m, rows([0, 1, 9, 10, 11])) == (3, 16)
    assert RS.games_back(L.m, rows([0, 1, 9, 10, 11, 12])) is None               # his fourth
    assert RS.games_back(L.m, rows([0, 6])) is None and RS.games_back(L.m, rows([0, 7])) == (1, 14)
    assert RS.games_back(L.m, rows([0])) is None and RS.games_back(L.m, []) is None
    # a long gap in which his team hardly played (a summer, then game 1) is not an absence
    assert RS.games_back(L.m, [("2026-04-10", "AAA"), (d[2], "AAA")]) is None
    assert RS.games_back(L.m, [("2026-04-10", "AAA"), (d[3], "AAA")]) == (1, RS._days("2026-04-10", d[3]))


# ── the payload ──────────────────────────────────────────────────────────────
def test_payload_has_big_and_a_failure_leaves_it_empty(monkeypatch, capsys):
    assert built(NOW)["big"] == []                               # no one on the synthetic slate had one
    seen = {}

    def fake(mcon, slate, cand, live, roster, official, seasons, trk=None, closes=None):
        seen.update(n=len(slate), closes=closes, seasons=tuple(seasons))
        return [{"pid": 1}]
    monkeypatch.setattr(RS, "big_games", fake)
    assert built(NOW)["big"] == [{"pid": 1}]
    assert seen["n"] >= 1 and seen["closes"] == {} and seen["seasons"] == SEASONS   # a test never reads the real closes

    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(RS, "big_games", boom)
    p = built(NOW)
    assert p["big"] == [] and p["props"] and "big games unavailable" in capsys.readouterr().out


# ── the page ─────────────────────────────────────────────────────────────────
@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_big_rungs():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "core.js").write_text(UI.JS_CORE)
    (d / "t.js").write_text("""const C = require('./core.js'), r = (a, b) => { const o = []; for (let i = a; i < b; i++) o.push(i + .5); return o; };
console.log(JSON.stringify([C.bigRungs([9.5, 4.5, 6.5, 5.5, 12.5, 3.5], 4.5, 11, 6), C.bigRungs(r(2, 15), 4.5, 13, 6),
  C.bigRungs(r(10, 40), 14.5, 34, 6), C.bigRungs(r(5, 9), 5.5, 6, 6), C.bigRungs(r(2, 9), null, 6, 6),
  C.bigRungs([], 4.5, 11, 6), C.bigRungs(r(14, 17), 14.5, 12, 6)]));""")
    a, b, c, few, alt, none, past = json.loads(subprocess.run([NODE, str(d / "t.js")], capture_output=True, text=True, check=True, cwd=d).stdout)
    assert a == [4.5, 5.5, 6.5, 9.5]                             # in order, from the main line, below what he did
    assert len(b) == 6 and b[0] == 4.5 and b[-1] == 12.5 and b == sorted(set(b))      # 13+ is the last rung
    assert len(c) == 6 and c[0] == 14.5 and c[-1] == 33.5 and c == sorted(set(c))
    assert few == [5.5, 6.5, 7.5]                                # three at least
    assert alt == [2.5, 3.5, 4.5, 5.5]                           # no main line: from the lowest
    assert none == [] and past == [14.5, 15.5, 16.5]             # his line already past what he did


def test_page_big_games():
    html = UI.page()
    # in the bottom bar, where the Flags list was (a saved Flags view opens it), and not one of Props' top tabs; the NFL
    # and the NHL have no such view, so a saved one falls back to Props there
    assert 'let VIEWS = [["props", "Props"], ["big", "Big Games"], ["wowy", "WOWY"], ["injuries", "Injuries"]];' in html
    assert html.count('["big", "Big Games"]') == 1 and 'big: "Big Games"' not in html and '"movers", "big"' not in html
    assert html.index('if (ST.view === "flags") ST.view = "big";') < html.index('if (!VIEWS.some(v => v[0] === ST.view)) ST.view = "props";')
    assert "  big: '<svg " in html and "ICON.flags" not in html and "  flags: '<svg " not in html
    # its own view, before the "No props yet" states: the list is there before the books post a line
    assert html.index('if (ST.view === "big") { bigRender(lst); return; }') < html.index("const onDate = D.props.filter(p => (gameOf(p.gid) || {}).date === ST.date), list = listProps();")
    assert 'ST.view === "big" || ALL_TABS.indexOf(ST.market) >= 0 ? "Apply"' in html      # it lists no props to count
    # the server's order (most unusual first) is never changed on the page
    view = html[html.index("function bigRender("): html.index("// audit/big_game/PLAN.md (amendment 1)")]
    assert ".sort(" not in view and ".reverse(" not in view
    # a player with no line opens his page by "v|pid|market"; his status comes from the full report
    assert "`v|${e.pid}|${e.market}`" in html and "return t || (r ? stTag(r.status) : \"\");" in html
    # a kept row can't miss the chip: the cache key has it
    assert '(bigOf(p.id) ? "|big" + bigOf(p.id).x : "")' in html


def test_sheet_states_the_result():
    """Nothing on it reads as a bet, and its numbers are the committed run's."""
    html = UI.page()
    sheet = html[html.index("const BIG_REC = "): html.index("function row(p) {")]
    assert "NOT A BET" in sheet and 'kv("Proven edge", "None")' in sheet and 'kv("Early lines, ladder prices", "Not tested")' in sheet
    res = json.loads((pathlib.Path(__file__).resolve().parent / "audit/big_game/result_amend1.20261130.json").read_text())["slices"]
    for lab, key in (("All big games", "All"), ("Line barely moved", "line moved little"), ("Line jumped", "line moved")):
        r = res[key]
        assert not r["passes"]
        assert f'["{lab}", {r["n"]}, {r["over"] * 100:.1f}, {r["fair"] * 100:.1f}, {r["roi"] * 100:.1f}]' in sheet, (lab, r["n"], r["over"], r["fair"], r["roi"])


# ── mutants: each guard is needed ────────────────────────────────────────────
def test_mutants():
    src = inspect.getsource(RS.big_games)

    def mutant(old, new):
        assert src.count(old) == 1, old
        ns = dict(vars(RS))
        exec(src.replace(old, new), ns)
        return ns["big_games"]

    def run(f, L):
        return f(L.m, L.slate, L.cand, L.live, L.roster, L.official, SEASONS, None, L.closes)

    L = League(); L.player(1, (4, 11))
    L.cand, L.live = [{"gid": "L1", "utc": "x", "home": "CCC", "away": "AAA"}] + L.slate, {"L1": {"state": "final"}}
    assert run(RS.big_games, L) == [] and run(mutant("and v[0] not in waiting", ""), L)
    L = League(); L.player(1, (4, 11)); L.official = {("2026-12-10", 1): {"status": "Out"}}
    assert run(RS.big_games, L) == [] and run(mutant('or (o and o["status"] == "Out")', ""), L)
    L = League(); L.player(1, (4, 11), last_min=5)
    assert run(RS.big_games, L) == [] and run(mutant("or last[3] < BIG_MINUTES", ""), L)
    L = League(); L.player(1, (4, 11))
    assert run(RS.big_games, L)[0]["min_avg"] == 25.0
    L = League(); L.player(1, (4, 11), last_min=45)
    assert run(mutant('last, base = mine[-1], mine[:-1][-BIG_BASE:]', 'last, base = mine[-1], mine[-BIG_BASE:]'), L)[0]["min_avg"] != 25.0
