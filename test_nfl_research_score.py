import json

import nfl_research as F
import nfl_research_score as S


def rec(over, fair=.5, **k):
    r = {"gid": "g", "date": "2026-11-01", "pid": 1, "stat": "rec_yds", "line": 50.5, "over": over, "fair": fair,
         "books": {"fd": {"rungs": [[50.5, 1.91, 1.91]], "main": 50.5}}, "l5": (0, 0), "l10": (0, 0), "l20": (0, 0),
         "szn": (0, 0), "tier": None, "windy": None, "fav": None, "move": None}
    r.update(k)
    return r


def test_scorecard_signals_and_windy():
    recs = [rec(False, windy=True), rec(False, windy=True), rec(True, windy=True), rec(True, windy=False),
            rec(True, tier="soft"), rec(False, tier="tough"), rec(True, fav=True)]
    sc = S.scorecard(recs)
    by = {s["signal"]: s for s in sc["signals"]}
    assert sc["props"] == 7 and by["Windy → under"]["n"] == 3 and by["Windy → under"]["wins"] == 2
    assert by["DvP (as shown)"]["n"] == 2 and by["DvP (as shown)"]["wins"] == 2
    assert by["Favored → over"]["n"] == 1 and by["Stale line (lagging book)"]["verdict"] == "no picks yet"
    assert by["Windy → under"]["verdict"] == "too few picks"


def test_stale_records_graded_at_the_lagging_line(tmp_path):
    p = tmp_path / "s.jsonl"
    flag = {"id": "g|1|rec_yds", "gid": "g", "pid": 1, "market": "rec_yds", "lead": "dk", "lag": "fd", "dir": "up",
            "to": [53.5, 1.9, 1.9], "lag_now": [50.5, 1.87, 1.87]}
    p.write_text(json.dumps(flag) + "\n" + json.dumps(dict(flag, to=[55.5, 1.9, 1.9])) + "\n")   # 2nd: same prop
    row = [None] * len(F.LOG_COLS)
    row[F.COL["rec_yds"]] = 61
    keys = {("g", 1, "rec_yds"): {"fd": {"close": {(53.5, "over"): 1.87, (53.5, "under"): 1.87}}}}
    out = S.stale_records(p, {("g", 1): row}, {"g": {"date": "2026-11-01"}}, keys)
    assert len(out) == 1 and out[0]["side"] == "over" and out[0]["over"] and out[0]["line"] == 50.5
    assert out[0]["followed"] and abs(out[0]["fair"] - .5) < 1e-9
    sc = S.scorecard([], out)
    st = sc["signals"][-1]
    assert st["n"] == 1 and st["wins"] == 1 and st["followed"] == 1.0
