import json, sys
sys.path.insert(0, ".")
from rolex_live import qualifies
B = json.load(open("audit/rolex/sel_v2_pool.json"))
TH = {"assists": 3, "rebounds": 4, "points": 8, "threes": 1.5}
split = lambda d: "DEV" if d < "2026-11-25" else "VALID" if d < "2026-12-12" else "TEST"
def H(b, k):
    o = b["side"] == "over"
    if k == "H1": return (b["vac"] >= TH[b["market"]] and b["ret"] < b["vac"]) if o else (b["ret"] >= TH[b["market"]] and b["vac"] < b["ret"])
    if k == "H2": return b["rank"] <= 2 if o else b["rank"] > 2
    if k == "H3": return b["du"] >= 0 if o else b["du"] <= 0
    if k == "H4": return b["mtrend"] > -4 if o else b["mtrend"] < 4
    if k == "H5": return all(H(b, x) for x in ("H1", "H2", "H3", "H4"))
    if k == "ALL": return True
    if k == "LIVE": return qualifies(b["spots"], b["usg0"], b["usg1"], b["side"], b["min"], b["ev"])
def f(s):
    if not s: return "   0          "
    return f"{len(s):4d} {100*sum(x['u'] for x in s)/len(s):+6.1f}% w{100*sum(x['win'] for x in s)/len(s):3.0f}%"
which = sys.argv[1:] or ["DEV"]
for side in ("over", "under"):
    print(f"--- {side}s ({' / '.join(which)})")
    for k in ("ALL", "LIVE", "H1", "H2", "H3", "H4", "H5"):
        print(f"  {k:5s}", "   ".join(f(([b for b in B if b["side"] == side and split(b["date"]) == s and H(b, k)])) for s in which))
    if "DEV" in which:
        for mk in ("points", "rebounds", "assists", "threes"):
            print(f"    H5 {mk:9s}", "   ".join(f([b for b in B if b["side"] == side and b["market"] == mk and split(b["date"]) == s and H(b, "H5")]) for s in which))
