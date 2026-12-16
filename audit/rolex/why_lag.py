import json, sys, collections, datetime as dt
sys.path.insert(0, ".")
from rolex_live import qualifies
P = lambda s: dt.datetime.fromisoformat(s[:19])
for f in ("bets_MODEL_0m", "bets_MODEL_5m", "bets_MODEL_15m"):
    B = [json.loads(l) for l in open(f"audit/rolex/run1/{f}.jsonl")]
    B = [b for b in B if b.get("u") is not None and qualifies(b["spots"], b["usg0"], b["usg1"], b["side"], b["min"], b["ev"])]
    best = {}
    for b in B:
        k = (b["date"], b["pid"])
        if k not in best or b["ev"] > best[k]["ev"]: best[k] = b
    B = list(best.values())
    print(f, len(B), f"{100*sum(b['u'] for b in B)/len(B):+.1f}%  at close {100*sum(b['u_close'] for b in B if b.get('u_close') is not None)/len(B):+.1f}%")
    buckets = collections.defaultdict(list)
    for b in B:
        lag = (P(b["bet_at"]) - P(b["news_at"])).total_seconds() / 60
        hrs_to_tip = None
        buckets["<10 min" if lag < 10 else "10-30" if lag < 30 else "30-120" if lag < 120 else "2h+"].append(b)
    for k in ("<10 min", "10-30", "30-120", "2h+"):
        x = buckets[k]
        if x: print(f"   bet {k:8s} after news: n={len(x):3d} {100*sum(b['u'] for b in x)/len(x):+6.1f}%  win {100*sum(b['win'] for b in x)/len(x):.0f}%")
