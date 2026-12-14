import sys, json, zlib, sqlite3, collections
sys.argv = [sys.argv[0], *sys.argv[1:3]]
exec(open("audit/lineups/lu_backtest.py").read().split('\nif __name__ == "__main__":')[0])
L = sqlite3.connect(f"file:{sys.argv[1].replace('nba_matchup', 'nba_lineups')}?immutable=1", uri=True)
snaps = []
for fetched, d, body in L.execute("SELECT fetched_at, date_et, body FROM snaps ORDER BY fetched_at"):
    try: j = json.loads(zlib.decompress(body))
    except Exception: j = json.loads(body)
    cur = {}
    for g in j.get("games", []):
        for side in ("homeTeam", "awayTeam"):
            t = g.get(side) or {}
            team, ps = t.get("teamAbbreviation"), t.get("players") or []
            st = [p for p in ps if p.get("position")]
            if team and len(st) == 5:
                cur[team] = ([int(p["personId"]) for p in st], all(p.get("lineupStatus") == "Confirmed" for p in st))
    snaps.append((fetched, d, cur))
def nba_at(d, team, cutoff):
    best = None
    for f, dd, cur in snaps:
        if dd == d and f <= cutoff and team in cur: best = cur[team]
    return best
def run(hh):
    res = collections.defaultdict(lambda: [0, 0, 0])
    for gid, d, home, away in games:
        cutoff = f"{d}T{hh}:00:00"
        official = official_at(d, cutoff); roster = roster_on(d)
        g = {"gid": gid, "date_et": d, "home": home, "away": away}
        for team in (home, away):
            truth = {p for p, (s, _m) in next(b for b in boxes[team] if b[0] == gid)[3].items() if s}
            if len(truth) != 5: continue
            ours = last_game(g, team, official, roster)
            if not ours: continue
            nb = nba_at(d, team, cutoff)
            ok = lambda p: (official.get((d, p)) or {}).get("status") not in RS.LINEUP_OUT
            if nb:
                blend = [p for p in nb[0] if ok(p)]
                blend += [p for p in ours if p not in blend][:5 - len(blend)]
            cands = {"ours (last game)": ours, "page now (NBA.com else current)": (nb[0] if nb else current(g, team, official, roster)),
                     "NBA.com if posted else ours": (nb[0] if nb else ours), "blend": (blend if nb else ours)}
            for k, five in cands.items():
                if not five: continue
                x = res[k]; hit = len(set(five) & truth); x[0] += 1; x[1] += hit; x[2] += hit == 5
    print(f"-- as of {hh}:00 UTC")
    for k, x in res.items(): print(f"   {k:34s} n={x[0]} starters {100*x[1]/5/x[0]:.1f}%  all five {100*x[2]/x[0]:.1f}%")
for hh in ("15", "18", "21", "23"): run(hh)
