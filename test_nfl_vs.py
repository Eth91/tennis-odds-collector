"""The NFL team defense tables (nfl_vs): every game of the season, with the players' closing lines."""
import json
import urllib.error

import nba_research_ui as UI
import nfl_research as R
import nfl_vs as V
from test_nfl_research import _log

ONE = R.ONE_SIDED


def _prop(name, espn, value, at="2026-09-27T17:00Z"):
    return {"type": {"name": name}, "athlete": {"$ref": f"http://x/athletes/{espn}?lang=en"}, "lastUpdated": at,
            "current": {} if value is None else {"target": {"value": value}}}


def test_every_game_of_the_season_not_the_last_eight():
    rows = [_log(gid=f"2026_{w:02d}_GB_CHI", date=f"2026-10-{w:02d}", opp="CHI", targets=5, rec_yds=w) for w in range(1, 13)]
    logs = {1: [_log(gid="2025_18_GB_CHI", date="2026-01-04", opp="CHI", targets=5)] + rows}
    every = R.vs_rows(logs, {1: "WR"}, ["CHI"], {1: "A"}, games=None, season=2026)["CHI"]
    assert [r[1][5:7] for r in every] == [f"{w:02d}" for w in range(12, 0, -1)]       # newest first, last season's left out
    assert len(R.vs_rows(logs, {1: "WR"}, ["CHI"], {1: "A"})["CHI"]) == R.VS_GAMES    # the payload's own table: as it was


def test_the_stored_line_is_fanduels_then_draftkings():
    b = {"boards": {"1|rec_yds|fd": [[45.5, 1.9, 1.9], [60.5, 3.0, 1.35]], "1|rec_yds|dk": [[47.5, 1.9, 1.9]],
                    "2|rec|dk": [[3.5, 1.8, 2.0]], "1|anytime_td|dk": [[0.5, 2.4, None]], "3|rec|dk": [[2.5, 1.5, None]]}}
    assert V.board_lines(b, ONE) == {"1|rec_yds": 45.5, "2|rec": 3.5, "1|anytime_td": 0.5}    # an alternate alone is no line
    assert V.board_lines(None, ONE) == {}


def test_espn_fills_what_the_store_lacks_once(tmp_path):
    (tmp_path / "b.json").write_text(json.dumps({"g2": {"boards": {"1|rec_yds|fd": [[45.5, 1.9, 1.9]]}}}))
    asked = []

    def get(u):
        asked.append(u)
        return json.dumps({"items": [_prop("Total Receiving Yards (incl. overtime)", 77, 44.5, "2026-09-27T17:00Z"),
                                     _prop("Total Receiving Yards (incl. overtime)", 77, 41.5, "2026-09-26T17:00Z"),
                                     _prop("1st Half Total Receiving Yards", 77, 20.5), _prop("Anytime Touchdown Scorer", 77, None),
                                     _prop("Total Receptions (incl. overtime)", 99, 4.5)]})
    go = lambda: V.lines_of(["g1", "g2"], {"g1": "401", "g2": "402"}, {"77": 1}, tmp_path / "b.json", ONE, tmp_path / "c.json", get)
    want = {"g1": {"1|rec_yds": 44.5, "1|anytime_td": 0.5}, "g2": {"1|rec_yds": 45.5, "1|anytime_td": 0.5}}
    assert go() == want                                     # the latest of ESPN's; the store's own line stands over it
    assert go() == want and len(asked) == 2                 # looked up once


def test_a_silent_espn_costs_one_try_and_is_asked_again(tmp_path):
    asked = []

    def down(u):
        asked.append(u)
        raise OSError("timed out")

    def none(u):
        raise urllib.error.HTTPError(u, 404, "none", None, None)
    go = lambda get: V.lines_of(["g1", "g2"], {"g1": "401", "g2": "402"}, {}, tmp_path / "b.json", ONE, tmp_path / "c.json", get)
    assert go(down) == {"g1": {}, "g2": {}} and len(asked) == 1 and not (tmp_path / "c.json").exists()
    assert go(none) == {"g1": {}, "g2": {}} and set(json.loads((tmp_path / "c.json").read_text())) == {"g1", "g2"}


def test_files_carry_the_line_beside_the_stat(tmp_path):
    rows = {"CHI": [["2026-09-14", "g1", "GB", 1, "A", "WR", {"rec_yds": 60, "rec": 4}]]}
    lines = {"g1": {"1|rec_yds": 44.5, "1|pass_yds": 1.5}}
    assert V.write(tmp_path, rows, lines) == 1
    j = json.loads((tmp_path / "nflvs" / "CHI.json").read_text())
    assert j == {"team": "CHI", "rows": [rows["CHI"][0] + [{"rec_yds": 44.5}]]}
    assert V.write(tmp_path, rows, lines) == 0              # nothing new: the file stays


def test_page_shows_the_line_and_every_game():
    html = UI.page()
    fn = html[html.index("function nflVsTable()"):html.index("function depthView()")]
    assert "<th>LINE</th><th>WEEK</th><th>DATE</th>" in fn and "MUP.more ? all : all.slice(0, 8)" in fn
    nm = html[html.index("function nflMatchup()"):html.index("function nflVsTable()")]
    assert "<span>All Games</span>" in nm and '"nflvs" : "vs"' in html
