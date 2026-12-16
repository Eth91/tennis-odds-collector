import json
import rolex_live as L


def test_rule():
    q = L.qualifies
    assert q([("teammate_out", 1)], 20.0, 23.0, "over", 30, 0.25)
    assert not q([("teammate_out", 1)], 20.0, 23.0, "under", 30, 0.25)          # overs only
    assert not q([("teammate_out", 1)], 20.0, 23.0, "over", 19.9, 0.25)         # minutes >= 20
    assert not q([("teammate_out", 1)], 20.0, 23.0, "over", 30, 0.19)           # EV >= 20%
    assert not q([("teammate_out", 1)], 20.0, 21.0, "over", 30, 0.25)           # usage move < 2, no lineup spot
    assert q([("teammate_out", 1), ("new_starter", 1)], 20.0, 21.0, "over", 30, 0.25)
    assert not q([("teammate_back", 1)], 20.0, 25.0, "over", 30, 0.5)           # teammate back alone: never
    assert not q([], 20.0, 25.0, "over", 30, 0.5)
    assert q([("self_back", 2)], None, None, "over", 25, 0.3)


def test_american():
    assert L.american(2.2) == "+120" and L.american(1.8) == "-125"


def test_times():
    assert L.et_date("2026-12-13T01:00:00") == "2026-12-12"                   # 8pm ET Saturday
    assert L.local_time("2026-12-13T01:00:00") == "7:00pm"                     # Alberta UTC-6


def test_grade(tmp_path, monkeypatch):
    import sqlite3
    db = tmp_path / "m.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE player_games (gid, pid, min, pts, reb, ast, fg3m)")
    c.executemany("INSERT INTO player_games VALUES (?,?,?,?,?,?,?)",
                  [("g", 1, 30, 20, 5, 4, 2), ("g", 2, 0, 0, 0, 0, 0), ("g", 3, 25, 10, 6, 3, 1)])
    c.commit()
    log = tmp_path / "p.jsonl"
    picks = [dict(gid="g", pid=1, player="A", market="points", side="over", line=18.5, price=1.9),
             dict(gid="g", pid=2, player="B", market="points", side="over", line=8.5, price=1.9),
             dict(gid="g", pid=3, player="C", market="rebounds", side="over", line=6.5, price=2.0),
             dict(gid="h", pid=4, player="D", market="points", side="over", line=8.5, price=1.9),
             dict(gid="g", pid=3, player="C", market="points", side="over", line=5.5, price=1.9)]   # old rule: no "top"
    for x in picks[:4]:
        x["top"] = False
    log.write_text("".join(json.dumps(p) + "\n" for p in picks))
    monkeypatch.setattr(L, "LOG", log)
    monkeypatch.setattr(L, "MATCHUP", str(db))
    monkeypatch.setattr(L, "CANDS", tmp_path / "none.jsonl")
    sent = []
    monkeypatch.setattr(L, "ping", lambda b, d, *a: sent.append(b))
    L.grade()
    out = [json.loads(x) for x in log.read_text().splitlines()]
    assert out[0]["win"] is True and abs(out[0]["u"] - 0.9) < 1e-9
    assert out[1]["win"] is None and out[1]["u"] == 0.0                         # DNP void
    assert out[2]["win"] is False and out[2]["u"] == -1.0
    assert "u" not in out[3]                                                    # not played yet
    assert out[4]["win"] is True and "1-1" in sent[0]                          # graded, but the old rule is not in the record
