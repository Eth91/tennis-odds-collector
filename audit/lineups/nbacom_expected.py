"""NBA.com's posted lineups: when each team's five first appears (vs tip) and how often it matches the box starters,
Expected and Confirmed; and how our last_game projection compares on the same team-games. Read-only."""
import json, sqlite3, sys, zlib, collections, datetime as dt
D = "/Users/ethandown/nba-engine-data/vm_20261214/"
L = sqlite3.connect(f"file:{D}nba_lineups.copy.sqlite?immutable=1", uri=True)
M = sqlite3.connect(f"file:{D}nba_matchup.copy.sqlite?immutable=1", uri=True)
LN = sqlite3.connect("file:/Users/ethandown/nba-engine-data/vm_backup_20261212/nba_lines.20261212.sqlite?immutable=1", uri=True)
tip = {}
for gid, t in LN.execute("SELECT gid, MIN(tip_utc) FROM game_lines GROUP BY gid") if 0 else []:
    pass
truth = collections.defaultdict(set)
gid_of = {}
for gid, d, team, pid, st in M.execute("SELECT p.gid, g.date, p.team, p.pid, p.starter FROM player_games p JOIN games g USING(gid) WHERE g.season='2026-27'"):
    gid_of[(d, team)] = gid
    if st: truth[(d, team)].add(pid)
first = {}      # (d, team) -> {status: (fetched_at, five)}
for fetched, d, body in L.execute("SELECT fetched_at, date_et, body FROM snaps ORDER BY fetched_at"):
    try: j = json.loads(zlib.decompress(body))
    except Exception: j = json.loads(body)
    for g in j.get("games", []):
        for side in ("homeTeam", "awayTeam"):
            t = g.get(side) or {}
            team, ps = t.get("teamAbbreviation"), t.get("players") or []
            st = [p for p in ps if p.get("position")]
            if not team or len(st) != 5: continue
            stat = "Confirmed" if all(p.get("lineupStatus") == "Confirmed" for p in st) else "Expected"
            k = (d, team)
            first.setdefault(k, {}).setdefault(stat, (fetched, {int(p["personId"]) for p in st}))
            first[k]["last"] = (fetched, {int(p["personId"]) for p in st}, stat)
res = collections.defaultdict(lambda: [0, 0, 0]); hours = collections.defaultdict(list)
for k, v in first.items():
    tr = truth.get(k)
    if not tr or len(tr) != 5: continue
    for stat in ("Expected", "Confirmed"):
        if stat in v:
            f, five = v[stat]
            r = res[stat]; r[0] += 1; r[1] += len(five & tr); r[2] += five == tr
            hours[stat].append(f[11:13])
print({s: f"n={r[0]} starters {100*r[1]/5/r[0]:.1f}% all five {100*r[2]/r[0]:.1f}%" for s, r in res.items()})
for s, h in hours.items():
    c = collections.Counter(h); print(s, "first seen hour UTC:", sorted(c.items()))

# NBA.com's five as it stood at 23:00 UTC on game day (Expected or Confirmed), like for like with the backtest's cutoff
at = {}
for fetched, d, body in L.execute("SELECT fetched_at, date_et, body FROM snaps WHERE fetched_at <= date_et || 'T23:00:00' ORDER BY fetched_at"):
    try: j = json.loads(zlib.decompress(body))
    except Exception: j = json.loads(body)
    for g in j.get("games", []):
        for side in ("homeTeam", "awayTeam"):
            t = g.get(side) or {}
            team, ps = t.get("teamAbbreviation"), t.get("players") or []
            st = [p for p in ps if p.get("position")]
            if team and len(st) == 5:
                at[(d, team)] = ({int(p["personId"]) for p in st}, all(p.get("lineupStatus") == "Confirmed" for p in st))
r = collections.defaultdict(lambda: [0, 0, 0])
for k, (five, conf) in at.items():
    tr = truth.get(k)
    if not tr or len(tr) != 5: continue
    for key in ("all", "conf" if conf else "exp"):
        x = r[key]; x[0] += 1; x[1] += len(five & tr); x[2] += five == tr
print("NBA.com five at 23:00 UTC:", {s: f"n={x[0]} starters {100*x[1]/5/x[0]:.1f}% all five {100*x[2]/x[0]:.1f}%" for s, x in r.items()})
json.dump({f"{d}|{t}": [sorted(v[0]), v[1]] for (d, t), v in at.items()}, open("audit/lineups/nbacom_at23.json", "w"))
