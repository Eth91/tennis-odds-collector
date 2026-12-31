"""nba_rosters.schedule: the NBA Cup championship (gameId 006…) only when asked for, marked, and never a season box."""
import nba_rosters as R


def _g(gid, utc, status=1):
    t = lambda tri, nick: {"teamTricode": tri, "teamName": nick}
    return {"gameId": gid, "gameDateEst": utc[:10] + "T00:00:00Z", "gameDateTimeUTC": utc, "gameStatus": status,
            "gameStatusText": "", "homeTeam": t("BOS", "Celtics"), "awayTeam": t("SAS", "Spurs")}


def test_cup_final_only_when_asked_and_no_box(monkeypatch, tmp_path):
    doc = {"leagueSchedule": {"gameDates": [{"games": [_g("0062600001", "2026-12-12T01:00:00Z"),
                                                       _g("0022601052", "2027-03-24T23:30:00Z"),
                                                       _g("0012600001", "2026-10-05T23:00:00Z")]}]}}
    monkeypatch.setattr(R, "_get", lambda url: doc)
    assert [g["gid"] for g in R.schedule()] == ["0022601052"]
    s = R.schedule(cup_final=True)
    assert [(g["gid"], g["cup_final"]) for g in s] == [("0062600001", True), ("0022601052", False)]
    # nba_lines matches a book's "Spurs @ Celtics" to the earliest unstarted game: the final, not March's
    import nba_lines as L
    assert L.match_event("San Antonio Spurs @ Boston Celtics", [g for g in s if g["status"] == 1])["gid"] == "0062600001"
    # a final Cup championship is never fetched as a season box
    monkeypatch.setattr(R, "CACHE", tmp_path / "boxes.json")
    fin = [dict(g, status=3) for g in s]
    asked = []
    monkeypatch.setattr(R, "_get", lambda url: asked.append(url) or (_ for _ in ()).throw(R.Blind("x")))
    R.season_boxes(fin)
    assert asked == [R.BOX.format("0022601052")]
