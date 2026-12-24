import datetime as dt
import json

import stale_lines as SL

NOW = dt.datetime(2026, 12, 22, 20, 0)
TIPS = {"g": "2026-12-23T01:00:00"}


def fl(fd, dk, ok=None, tips=TIPS, now=NOW):
    ok = ok or {"fd": NOW - dt.timedelta(minutes=1), "dk": NOW - dt.timedelta(minutes=1)}
    return SL.flags({("g", 7, "rush_yds"): {"fd": fd, "dk": dk}}, ok, tips, now)


AGREE = [["2026-12-22T15:00:00", 31.5, 1.88, 1.88]]


def test_agreed_then_one_moved_is_flagged():
    f = fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]])
    assert len(f) == 1 and f[0]["lead"] == "fd" and f[0]["lag"] == "dk" and f[0]["dir"] == "up"
    assert f[0]["from"][0] == 31.5 and f[0]["to"][0] == 34.5 and f[0]["lag_now"][0] == 31.5


def test_price_only_change_is_not_a_move():
    assert fl(AGREE + [["2026-12-22T19:00:00", 31.5, 1.7, 2.1]], [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]]) == []


def test_lagger_not_scraped_since_the_move():
    ok = {"fd": NOW, "dk": dt.datetime(2026, 12, 22, 19, 1)}        # dk's last good scrape: 1 min after the move
    assert fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]], ok) == []


def test_dead_leader_feed():
    ok = {"fd": NOW - dt.timedelta(minutes=45), "dk": NOW}
    assert fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]], ok) == []


def test_gap_already_there_and_lagger_moved_too():
    assert fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T14:00:00", 30.5, 1.9, 1.87]]) == []
    assert fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]],
              [["2026-12-22T14:00:00", 31.5, 1.9, 1.87], ["2026-12-22T19:30:00", 33.5, 1.9, 1.87]]) == []


def test_started_game_old_move_and_pull():
    moved = AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]]
    dk = [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]]
    assert fl(moved, dk, tips={"g": "2026-12-22T19:30:00"}) == []
    assert fl(AGREE + [["2026-12-22T12:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T11:00:00", 31.5, 1.9, 1.87]]) == []
    assert fl(moved + [["2026-12-22T19:40:00", None, None, None]], dk) == []          # leader pulled it
    assert fl(moved, dk + [["2026-12-22T19:40:00", None, None, None]]) == []          # lagger pulled it


def test_log_fires_once(tmp_path):
    f = fl(AGREE + [["2026-12-22T19:00:00", 34.5, 1.88, 1.88]], [["2026-12-22T14:00:00", 31.5, 1.9, 1.87]])
    p = tmp_path / "s.jsonl"
    assert SL.log(f, "nfl", NOW.replace(tzinfo=dt.timezone.utc), p) == 1
    assert SL.log(f, "nfl", NOW.replace(tzinfo=dt.timezone.utc), p) == 0
    r = json.loads(p.read_text().splitlines()[0])
    assert r["sport"] == "nfl" and r["fired_at"].startswith("2026-12-22T20:00")
