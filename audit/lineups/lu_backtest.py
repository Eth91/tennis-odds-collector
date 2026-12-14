"""Projected starting fives vs the real starters, 2026-27. Input = the official report as it stood at 6pm ET
(23:00 UTC) on game day, the box scores before that day, the roster = each player's latest team. Read-only.

  python3 audit/lineups/lu_backtest.py MATCHUP_DB NEWS_DB [variant ...]
"""
import sqlite3
import sys
from collections import defaultdict

sys.path.insert(0, "/Users/ethandown/nba-engine")
import nba_research as RS                                                     # noqa: E402

MDB, NDB = sys.argv[1], sys.argv[2]
SEASONS = ("2025-26", "2026-27")
m = sqlite3.connect(f"file:{MDB}?immutable=1", uri=True)
n = sqlite3.connect(f"file:{NDB}?immutable=1", uri=True)
teams = sorted({t for (t,) in m.execute("SELECT DISTINCT team FROM player_games")})
boxes = RS.team_boxes(m, teams, SEASONS)
slots = RS.start_slots(m, SEASONS)
games = m.execute("SELECT gid, date, home, away FROM games WHERE season='2026-27' AND gid LIKE '002%' AND home_pts IS NOT NULL "
                  "ORDER BY date").fetchall()
apps = defaultdict(list)                                    # pid -> [(date, team, pos)]
for pid, d, team, pos in m.execute("SELECT p.pid, g.date, p.team, p.pos FROM player_games p JOIN games g USING(gid) "
                                   "WHERE p.min > 0 ORDER BY g.date"):
    apps[pid].append((d, team, pos or ""))
names = {pid: nm for pid, nm in n.execute("SELECT pid, player FROM snapshots WHERE pid IS NOT NULL GROUP BY pid")}
gen = {}
for pid, v in apps.items():
    ps = [p for _d, _t, p in v if p]
    gen[pid] = max(set(ps), key=ps.count) if ps else ""
POS_GEN = {"PG": "G", "SG": "G", "G": "G", "SF": "F", "PF": "F", "F": "F", "C": "C"}


def roster_on(d):
    out = {}
    for pid, v in apps.items():
        prev = [x for x in v if x[0] < d]
        if prev:
            out[str(pid)] = [prev[-1][1], names.get(pid, str(pid)), POS_GEN.get(gen[pid], "F")]
    return out


def official_at(d, cutoff):
    row = n.execute("SELECT mark FROM snapshots WHERE game_date=? AND published_at<=? ORDER BY published_at DESC LIMIT 1",
                    (d, cutoff)).fetchone()
    if not row:
        return {}
    return {(d, int(pid)): {"status": st} for pid, st in n.execute(
        "SELECT pid, status FROM snapshots WHERE game_date=? AND mark=? AND pid IS NOT NULL", (d, row[0]))}


VARIANTS = {}


def variant(f):
    VARIANTS[f.__name__] = f
    return f


@variant
def current(g, team, official, roster):
    r = RS.projected_lineups([g], boxes, official, roster, {}, slots)
    e = r.get(f"{g['date_et']}|{team}")
    return [s[0] for s in e["starters"]] if e else None


def _hist(team, d):
    return [b for b in boxes.get(team, []) if b[1] < d and b[2] == "2026-27"]


@variant
def rate5(g, team, official, roster, k=5, cut=0.6, carry=True):
    """Each available player's start rate over his last k games for the team: the ones at `cut` or more start (most
    starts first); open spots go to the current method's replacements."""
    d = g["date_et"]
    seasonb = _hist(team, d)
    if len(seasonb) < RS.USUAL_MIN:
        return None
    mine = {int(p) for p, v in roster.items() if v[0] == team}
    ok = lambda p: (official.get((d, p)) or {}).get("status") not in RS.LINEUP_OUT
    rate, mins, recent = {}, {}, {}
    for p in mine:
        his = [b[3][p] for b in seasonb if p in b[3]][-k:]
        if his:
            rate[p] = sum(s for s, _m in his) / len(his)
            mins[p] = sum(mn for _s, mn in his) / len(his)
    core = sorted([p for p in rate if ok(p) and rate[p] >= cut], key=lambda p: (-rate[p], -mins[p]))[:5]
    if len(core) == 5 or not carry:
        five = core
    else:                                                 # fill: the current method's pick for the missing ones
        cur = current(g, team, official, roster) or []
        five = core + [p for p in cur if p not in core][:5 - len(core)]
    while len(five) < 5:
        c = [p for p in mine if p not in five and ok(p) and p in mins]
        if not c:
            break
        five.append(max(c, key=lambda p: (rate.get(p, 0), mins[p])))
    return five


@variant
def rate3(g, team, official, roster):
    return rate5(g, team, official, roster, k=3, cut=0.67)


@variant
def rate5_50(g, team, official, roster):
    return rate5(g, team, official, roster, k=5, cut=0.5)


@variant
def last_game(g, team, official, roster):
    """Last game's five; anyone Out/Doubtful replaced the current way; a regular starter back from injury returns
    in place of whoever replaced him."""
    d = g["date_et"]
    seasonb = _hist(team, d)
    if len(seasonb) < RS.USUAL_MIN:
        return None
    mine = {int(p) for p, v in roster.items() if v[0] == team}
    ok = lambda p: (official.get((d, p)) or {}).get("status") not in RS.LINEUP_OUT
    last5 = [p for p, (s, _m) in seasonb[-1][3].items() if s and p in mine]
    # returners: started >= 4 of their last 5 team games played, missed the last team game, available tonight
    ret = []
    for p in mine:
        if p in seasonb[-1][3] or not ok(p):
            continue
        his = [b[3][p] for b in seasonb if p in b[3]][-5:]
        if len(his) >= 3 and sum(s for s, _m in his) >= 0.8 * len(his):
            ret.append(p)
    cur = current(g, team, official, roster) or []
    five = [p for p in last5 if ok(p)]
    for p in ret:                                          # back in: out goes the newest starter (fewest season starts)
        if len(five) >= 5:
            st = lambda q: sum(b[3][q][0] for b in seasonb if q in b[3])
            five.remove(min(five, key=st))
        five.append(p)
    five += [p for p in cur if p not in five][:5 - len(five)]
    return five[:5]


def main(names_wanted):
    res = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))     # variant -> half -> [teams, starters right, exact]
    miss = defaultdict(lambda: defaultdict(int))
    for gid, d, home, away in games:
        official = official_at(d, d + "T23:00:00")
        roster = roster_on(d)
        g = {"gid": gid, "date_et": d, "home": home, "away": away}
        half = "A" if d < "2026-11-17" else "B"
        for team in (home, away):
            truth = {p for p, (s, _m) in next(b for b in boxes[team] if b[0] == gid)[3].items() if s}
            if len(truth) != 5:
                continue
            for v in names_wanted:
                five = VARIANTS[v](g, team, official, roster)
                if five is None:
                    continue
                hit = len(set(five) & truth)
                r = res[v][half]
                r[0] += 1
                r[1] += hit
                r[2] += hit == 5
                miss[v][5 - hit] += 1
    for v in names_wanted:
        a, b = res[v]["A"], res[v]["B"]
        tot = [a[i] + b[i] for i in range(3)]
        print(f"{v:10s} teams {tot[0]:4d}  starters right {100 * tot[1] / (5 * tot[0]):5.1f}%  all five {100 * tot[2] / tot[0]:5.1f}%"
              f"  | A {100 * a[1] / (5 * a[0]):5.1f}% / {100 * a[2] / a[0]:5.1f}%  B {100 * b[1] / (5 * b[0]):5.1f}% / {100 * b[2] / b[0]:5.1f}%"
              f"  wrong 0/1/2/3+: {miss[v][0]}/{miss[v][1]}/{miss[v][2]}/{sum(c for k, c in miss[v].items() if k >= 3)}")



def _qsit(d, team, official, roster, seasonb, mode):
    """Questionable players treated as out: mode 'missed' = Q and missed the team's last game."""
    out = {}
    for (dd, p), s in official.items():
        if dd != d or s.get("status") != "Questionable":
            continue
        if mode == "missed" and p not in seasonb[-1][3]:
            out[(dd, p)] = {"status": "Out"}
    return out


@variant
def last_game_q(g, team, official, roster):
    d = g["date_et"]
    seasonb = _hist(team, d)
    if len(seasonb) < RS.USUAL_MIN:
        return None
    off2 = dict(official)
    off2.update(_qsit(d, team, official, roster, seasonb, "missed"))
    return last_game(g, team, off2, roster)


@variant
def last_game_r3(g, team, official, roster):
    """returners need 3 of their last 3 games started"""
    d = g["date_et"]
    seasonb = _hist(team, d)
    if len(seasonb) < RS.USUAL_MIN:
        return None
    mine = {int(p) for p, v in roster.items() if v[0] == team}
    ok = lambda p: (official.get((d, p)) or {}).get("status") not in RS.LINEUP_OUT
    last5 = [p for p, (s, _m) in seasonb[-1][3].items() if s and p in mine]
    ret = []
    for p in mine:
        if p in seasonb[-1][3] or not ok(p):
            continue
        his = [b[3][p] for b in seasonb if p in b[3]][-3:]
        if len(his) >= 2 and all(s for s, _m in his):
            ret.append(p)
    cur = current(g, team, official, roster) or []
    five = [p for p in last5 if ok(p)]
    for p in ret:
        if len(five) >= 5:
            st = lambda q: sum(b[3][q][0] for b in seasonb if q in b[3])
            five.remove(min(five, key=st))
        five.append(p)
    five += [p for p in cur if p not in five][:5 - len(five)]
    return five[:5]


if __name__ == "__main__":
    main(sys.argv[3:] or list(VARIANTS))
