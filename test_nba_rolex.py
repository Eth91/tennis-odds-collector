import nba_rolex as X


def row(gid, date, team, pid, mn, starter=0, **k):
    r = {"gid": gid, "date": date, "team": team, "pid": pid, "pos": "G", "starter": starter}
    r.update({c: 0.0 for c in X.COLS})
    r.update(min=float(mn), **{a: float(b) for a, b in k.items()})
    return r


def hist(spec):
    """spec: list of (date, {pid: (min, starter)})."""
    rows = []
    for i, (d, ps) in enumerate(spec):
        for p, (m, s) in ps.items():
            rows.append(row(f"g{i}", d, "AAA", p, m, s))
    return X.Hist(rows)


def test_return_game_counts_games_back_after_a_gap():
    h = hist([("2026-11-01", {1: (30, 1), 2: (20, 0)}), ("2026-11-02", {1: (0, 0), 2: (25, 0)}),
              ("2026-11-03", {1: (0, 0), 2: (25, 0)}), ("2026-11-04", {1: (28, 1), 2: (20, 0)})])
    assert X.Hist.return_game(h, "AAA", "2026-11-04", 1) == (1, 2)   # tonight is game 1 back after 2 missed
    assert X.Hist.return_game(h, "AAA", "2026-11-05", 1) == (2, 2)
    assert X.Hist.return_game(h, "AAA", "2026-11-05", 2) is None     # never missed


def test_return_game_needs_two_missed_and_a_prior_game():
    h = hist([("2026-11-01", {1: (30, 1)}), ("2026-11-02", {1: (0, 0)})])
    assert X.Hist.return_game(h, "AAA", "2026-11-03", 1) is None     # one missed only
    h = hist([("2026-11-01", {2: (30, 1)}), ("2026-11-02", {2: (30, 1)})])
    assert X.Hist.return_game(h, "AAA", "2026-11-03", 1) is None     # a debut, not a return


def test_start_streak():
    h = hist([("2026-11-01", {1: (20, 0)}), ("2026-11-02", {1: (22, 0)})])
    assert h.start_streak("AAA", "2026-11-03", 1, True) == ("new_starter", 1)
    assert h.start_streak("AAA", "2026-11-03", 1, False) is None
    h = hist([("2026-11-01", {1: (20, 0)}), ("2026-11-02", {1: (30, 1)}), ("2026-11-03", {1: (30, 1)})])
    assert h.start_streak("AAA", "2026-11-04", 1, True) == ("new_starter", 3)
    h = hist([(f"2026-11-0{i}", {1: (30, 1)}) for i in range(1, 5)])
    assert h.start_streak("AAA", "2026-11-05", 1, True) is None      # always started
    assert h.start_streak("AAA", "2026-11-05", 1, False) == ("to_bench", 1)


def test_grade_and_push():
    u, w = X.grade(20, 19.5, "over", 1.9)
    assert abs(u - 0.9) < 1e-9 and w is True
    assert X.grade(20, 19.5, "under", 1.9) == (-1.0, False)
    assert X.grade(20, 20.0, "over", 1.9) == (0.0, None)


def test_beat_close():
    assert X.beat_close("over", 19.5, 1.9, 1.9, (20.5, 1.9, 1.9)) == 1
    assert X.beat_close("under", 19.5, 1.9, 1.9, (20.5, 1.9, 1.9)) == -1
    assert X.beat_close("over", 19.5, 1.9, 1.9, (19.5, 1.8, 2.0)) == 1      # over got shorter at the same line
    assert X.beat_close("under", 19.5, 1.9, 1.9, (19.5, 1.8, 2.0)) == -1
    assert X.beat_close("over", 19.5, 1.9, 1.9, (19.5, 1.9, 1.9)) == 0


def test_rung_at_time_then_first_after():
    gl = X.GameLines({("p", "points", "fd"): [("2026-11-01T10:00:00", {(19.5, "over"): 1.9}),
                                              ("2026-11-01T12:00:00", {(19.5, "over"): 1.9, (19.5, "under"): 1.9}),
                                              ("2026-11-01T14:00:00", {})]})
    k = ("p", "points", "fd")
    assert X.GameLines.rung(gl, k, "2026-11-01T11:00:00", "2026-11-02") == ("2026-11-01T12:00:00", 19.5, 1.9, 1.9)
    assert gl.rung(k, "2026-11-01T13:00:00", "2026-11-02") == ("2026-11-01T13:00:00", 19.5, 1.9, 1.9)
    assert gl.rung(k, "2026-11-01T15:00:00", "2026-11-02") is None          # pulled
    assert gl.rung(k, "2026-11-01T11:00:00", "2026-11-01T11:30:00") is None # nothing before tip


def test_main_rung_picks_nearest_even():
    st = {(18.5, "over"): 1.6, (18.5, "under"): 2.3, (19.5, "over"): 1.92, (19.5, "under"): 1.88}
    assert X.main_rung(st)[0] == 19.5


def test_lineup_and_limit_regexes():
    m = X.LINEUP_RE.search("Lineup alert: Cavs will start Harden, Mitchell, Watson, Mobley, Allen on Thursday.")
    assert m.group(1).lower() == "cavs" and m.group(3) == "Thursday"
    assert X.LIMIT_RE.search("Kyrie Irving (knee) will have a minutes restriction Friday")
    assert X.NO_LIMIT_RE.search("Alperen Sengun (back) won't have a minutes limit Saturday")
    assert X.NO_LIMIT_RE.search("He will have no minutes restriction.")
    assert not X.NO_LIMIT_RE.search("Kyrie Irving (knee) will have a minutes restriction Friday")
    r = X.RANGE_RE.search("He's on roughly 16-20 minutes restriction")
    assert (int(r.group(1)) + int(r.group(2))) / 2 == 18


def test_game_date_for_weekday():
    assert X.game_date_for("2026-10-23T18:08:58+00:00", "Friday") == "2026-10-23"
    assert X.game_date_for("2026-10-24T01:00:00+00:00", "Friday") == "2026-10-23"   # still Friday evening ET
    assert X.game_date_for("2026-10-24T01:00:00+00:00", "Saturday") == "2026-10-24"
