"""Live-rule bets in the backtest (run1, MODEL 5m, one per player-night by EV) split by the reasons the 12-14 picks lost:
season hit rate at the line, market, the player's own usage going down, last-10 average vs the line, minutes trend.
First half (to 11-16) vs second half."""
import json, sqlite3, sys, collections
sys.path.insert(0, ".")
from rolex_live import qualifies
M = sqlite3.connect("file:/Users/ethandown/nba-engine-data/vm_20261214/nba_matchup.copy.sqlite?immutable=1", uri=True)
col = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
log = collections.defaultdict(list)
for pid, d, mn, pts, reb, ast, f3, st in M.execute("SELECT p.pid, g.date, p.min, p.pts, p.reb, p.ast, p.fg3m, p.starter FROM player_games p JOIN games g USING(gid) WHERE g.season='2026-27' ORDER BY g.date"):
    if mn: log[pid].append((d, mn, {"pts": pts, "reb": reb, "ast": ast, "fg3m": f3}, st))
B = [json.loads(l) for l in open("audit/rolex/run1/bets_MODEL_5m.jsonl")]
B = [b for b in B if b.get("u") is not None and qualifies(b["spots"], b["usg0"], b["usg1"], b["side"], b["min"], b["ev"])]
best = {}
for b in B:
    k = (b["date"], b["pid"])
    if k not in best or b["ev"] > best[k]["ev"]: best[k] = b
B = list(best.values())
for b in B:
    h = [r for r in log[b["pid"]] if r[0] < b["date"]]
    c = col[b["market"]]
    b["n"] = len(h)
    b["shr"] = sum(r[2][c] > b["line"] for r in h) / len(h) if h else None
    b["imp"] = 1 / b["price"]
    m5 = [r[1] for r in h[-5:]]; m10 = [r[1] for r in h[-10:]]
    b["mtrend"] = (sum(m5[-3:]) / 3 - sum(m10) / len(m10)) if len(m5) >= 3 else 0
    b["du"] = (b["usg1"] - b["usg0"]) if b["usg0"] is not None and b["usg1"] is not None else 0.0
def rep(label, xs):
    if not xs: print(f"  {label:44s} n=0"); return
    a = [x for x in xs if x["date"] < "2026-11-17"]; z = [x for x in xs if x["date"] >= "2026-11-17"]
    f = lambda s: f"{len(s):4d} {100*sum(x['u'] for x in s)/len(s):+6.1f}%" if s else "   0       "
    print(f"  {label:44s} all {f(xs)}   1st half {f(a)}   2nd half {f(z)}   win {100*sum(x['win'] for x in xs)/len(xs):.0f}%")
print("LIVE RULE in backtest:"); rep("all", B)
print("\nby market:")
for mk in ("points", "rebounds", "assists", "threes"): rep(mk, [b for b in B if b["market"] == mk])
print("\nseason hit rate at the line vs the price's implied chance:")
rep("season hit rate >= implied", [b for b in B if b["shr"] is not None and b["shr"] >= b["imp"]])
rep("season hit rate < implied", [b for b in B if b["shr"] is not None and b["shr"] < b["imp"]])
rep("season hit rate < implied - 10 pts", [b for b in B if b["shr"] is not None and b["shr"] < b["imp"] - .10])
print("\nlast-10 average vs the line:")
rep("last10 >= line", [b for b in B if b["last10"] >= b["line"]])
rep("last10 < line", [b for b in B if b["last10"] < b["line"]])
print("\nhis usage went DOWN but bet is assists/rebounds over:")
rep("usage down", [b for b in B if b["du"] < 0])
rep("usage up", [b for b in B if b["du"] >= 0])
rep("assists over, usage up (shots, not passes)", [b for b in B if b["market"] == "assists" and b["du"] >= 2])
print("\nminutes trend (last 3 vs last 10):")
rep("minutes falling 4+", [b for b in B if b["mtrend"] <= -4])
rep("minutes steady/up", [b for b in B if b["mtrend"] > -4])
print("\nspot has a teammate BACK too:")
rep("teammate back in spots", [b for b in B if any(k == "teammate_back" for k, _ in b["spots"])])
rep("no teammate back", [b for b in B if not any(k == "teammate_back" for k, _ in b["spots"])])
print("\ncombined: season hit >= implied AND last10 >= line AND minutes not falling:")
good = [b for b in B if b["shr"] is not None and b["shr"] >= b["imp"] and b["last10"] >= b["line"] and b["mtrend"] > -4]
rep("all three", good); rep("the rest", [b for b in B if b not in good])
