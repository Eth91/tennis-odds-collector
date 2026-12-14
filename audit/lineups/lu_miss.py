import sys, collections
sys.argv = [sys.argv[0], *sys.argv[1:3]]
exec(open("audit/lineups/lu_backtest.py").read().split('\nif __name__ == "__main__":')[0])
why_p, why_t = collections.Counter(), collections.Counter()
for gid, d, home, away in games:
    official = official_at(d, d + "T23:00:00"); roster = roster_on(d)
    g = {"gid": gid, "date_et": d, "home": home, "away": away}
    for team in (home, away):
        box = next(b for b in boxes[team] if b[0] == gid)[3]
        truth = {p for p, (s, _m) in box.items() if s}
        if len(truth) != 5: continue
        five = last_game(g, team, official, roster)
        if not five: continue
        sb = _hist(team, d)
        for p in set(five) - truth:          # we said starts, he didn't
            st = (official.get((d, p)) or {}).get("status")
            played = p in box
            why_p[("Q/Prob: " + st if st else "not on report") + (" -> came off bench" if played else " -> did NOT play")] += 1
        for p in truth - set(five):          # he started, we missed him
            st = (official.get((d, p)) or {}).get("status")
            in_last = p in sb[-1][3]; started_last = in_last and sb[-1][3][p][0]
            ns = sum(b[3][p][0] for b in sb if p in b[3])
            why_t[("played last game off bench" if in_last else "missed last game") + (f", on report {st}" if st else "") + (", never started this season" if ns == 0 else "")] += 1
print("PREDICTED starter who didn't start:"); [print(f"  {v:4d} {k}") for k, v in why_p.most_common()]
print("ACTUAL starter we missed:"); [print(f"  {v:4d} {k}") for k, v in why_t.most_common()]
