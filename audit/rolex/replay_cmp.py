import json, sys
sys.path.insert(0, ".")
from rolex_live import qualifies
D = "/Users/ethandown/nba-engine-data/vm_20261216/"
B = [json.loads(l) for l in open("audit/rolex/replay/bets_MODEL_5m.jsonl")]
B = [b for b in B if qualifies(b["spots"], b["usg0"], b["usg1"], b["side"], b["min"], b["ev"])]
best = {}
for b in B:
    k = (b["date"], b["pid"])
    if k not in best or b["ev"] > best[k]["ev"]: best[k] = b
B = sorted(best.values(), key=lambda b: (b["date"], b["bet_at"]))
L = [json.loads(l) for l in open(D + "rolex_picks.jsonl")]
names = {p["pid"]: p["player"] for p in L}
lk = {(p["date"], p["pid"]): p for p in L}
bk = {(b["date"], b["pid"]): b for b in B}
for date in sorted({k[0] for k in list(lk) + list(bk)}):
    print("=====", date)
    for k in sorted(set(lk) | set(bk), key=lambda k: k[1]):
        if k[0] != date: continue
        l, b = lk.get(k), bk.get(k)
        nm = (l or {}).get("player") or str(k[1])
        f = lambda x, t: f'{x["market"]:8s} o{x["line"]} @{x["price"]:.2f} {x["book"]} ev {x["ev"]:.2f} at {x[t][11:16]}' if x else "-"
        res = f'actual {b.get("actual")} u {b.get("u")}' if b else ""
        print(f"  {nm:24s} LIVE {f(l, 'picked_at'):46s} | REPLAY {f(b, 'bet_at'):46s} news {b['news_at'][11:16] if b else ''} {res}")
s = [b for b in B if b.get("u") is not None]
print("replay live-rule:", len(s), "bets", sum(b["win"] for b in s), "W", round(sum(b["u"] for b in s), 2), "u")
