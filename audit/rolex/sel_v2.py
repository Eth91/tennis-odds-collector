"""Selection v2 (NBA_ROLEX_PREREG.md): features for every MODEL +5m bet, then H1-H5 on DEV / VALID / TEST."""
import json, sys, collections
sys.path.insert(0, ".")
import nba_rolex as R
from rolex_live import qualifies
D = "/Users/ethandown/nba-engine-data/vm_20261216/"
R.URI = "immutable=1"
rows = R.load_box(D + "nba_matchup.copy.sqlite", "2026-27")
h = R.Hist(rows)
team_of = collections.defaultdict(set)
for r in rows: team_of[r["pid"]].add(r["team"])
names = R.Names(D + "rolex_mini.sqlite", team_of)
ud_ev, _ = R.parse_underdog(D + "underdog_nba_log.jsonl", names, None)
lineups, limits = collections.defaultdict(list), collections.defaultdict(list)
for e in ud_ev:
    (lineups[(e[1], e[2])] if e[0] == "lineup" else limits[(e[1], e[2])]).append((e[3], e[4]) if e[0] == "lineup" else (e[3], e[0], e[4]))
for v in list(lineups.values()) + list(limits.values()): v.sort(key=lambda x: x[0])
reps = R.Reports(D + "nba_news.copy.sqlite")
COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
B = [json.loads(l) for l in open("audit/rolex/run1/bets_MODEL_5m.jsonl")] + \
    [json.loads(l) for l in open("audit/rolex/replay/bets_MODEL_5m.jsonl") if json.loads(l)["date"] >= "2026-12-12"]
B = [b for b in B if b.get("u") is not None]
def pg(team, date, pid, col, n=10):
    xs = [b[pid][col] for _d, _g, b in h.before(team, date) if pid in b and b[pid]["min"] > 0][-n:]
    return sum(xs) / len(xs) if xs else 0.0
P = lambda s: __import__("datetime").datetime.fromisoformat(s[:19])
for b in B:
    team, date, col, t = b["team"], b["date"], COL[b["market"]], b["news_at"]
    prior = h.before(team, date)
    recent = {p for _d, _g, x in prior[-10:] for p, r in x.items() if r["min"] > 0}
    rot = h.rotation(team, date)
    prev_rep = reps.at(prior[-1][0], team, "9999") if prior else {}
    _s, active, absent, back, _st, _l = R.team_news(h, reps, lineups, limits, team, date, t, recent, rot, prev_rep)
    b["vac"] = sum(pg(team, date, x, col) for x in absent if x != b["pid"])
    b["ret"] = sum(pg(team, date, x, col) for x in back if x != b["pid"])
    act = [p for p in active if p in rot or p == b["pid"]]
    order = sorted(act, key=lambda p: -pg(team, date, p, col))
    b["rank"] = order.index(b["pid"]) + 1 if b["pid"] in order else 99
    b["du"] = (b["usg1"] - b["usg0"]) if b["usg0"] is not None and b["usg1"] is not None else 0.0
    m = [x[b["pid"]]["min"] for _d, _g, x in prior if b["pid"] in x and x[b["pid"]]["min"] > 0]
    b["mtrend"] = (sum(m[-3:]) / 3 - sum(m[-10:]) / len(m[-10:])) if len(m) >= 3 else 0.0
    b["late"] = (P(b.get("close_at", b["bet_at"])) - P(b["bet_at"])).total_seconds()  # unused
json.dump(B, open("audit/rolex/sel_v2_pool.json", "w"))
print(len(B), "bets with features")
