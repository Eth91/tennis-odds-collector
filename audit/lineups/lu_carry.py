import sys, collections, datetime as dt
sys.argv = [sys.argv[0], *sys.argv[1:3]]
exec(open("audit/lineups/lu_backtest.py").read().split('\nif __name__ == "__main__":')[0])
def official_carry(d, cutoff, teams_):
    off = official_at(d, cutoff)
    listed = {t for (t,) in n.execute("SELECT DISTINCT team FROM snapshots WHERE game_date=? AND published_at<=?", (d, cutoff))}
    slate = [(d, t) for t in teams_]
    for (dd, t) in slate:
        if t in listed: continue
        row = n.execute("SELECT game_date, mark FROM snapshots WHERE team=? AND game_date<? AND published_at<=? ORDER BY game_date DESC, published_at DESC LIMIT 1", (t, d, cutoff)).fetchone()
        if not row: continue
        for pid, st in n.execute("SELECT pid, status FROM snapshots WHERE game_date=? AND mark=? AND team=? AND pid IS NOT NULL", (row[0], row[1], t)):
            off[(d, int(pid))] = {"status": st}
    return off
for label, cut in (("day before 23:00 UTC", lambda d: (dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat() + "T23:00:00"),
                   ("game day 15:00 UTC", lambda d: d + "T15:00:00")):
    res = collections.defaultdict(lambda: [0, 0, 0])
    for gid, d, home, away in games:
        c = cut(d); roster = roster_on(d); g = {"gid": gid, "date_et": d, "home": home, "away": away}
        offs = {"report only": official_at(d, c), "report + last report if not filed": official_carry(d, c, (home, away))}
        for team in (home, away):
            truth = {p for p, (s, _m) in next(b for b in boxes[team] if b[0] == gid)[3].items() if s}
            if len(truth) != 5: continue
            for ok_, off in offs.items():
                for v in ("current", "last_game"):
                    five = VARIANTS[v](g, team, off, roster)
                    if not five: continue
                    x = res[(v, ok_)]; h = len(set(five) & truth); x[0] += 1; x[1] += h; x[2] += h == 5
    print("--", label)
    for k, x in res.items(): print(f"   {k[0]:10s} {k[1]:36s} starters {100*x[1]/5/x[0]:.1f}%  all five {100*x[2]/x[0]:.1f}%")
