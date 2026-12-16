"""Model overs (EV >= 5%, first sighting, +5m) by prop type, singles vs combos, DEV/VALID/TEST; BLIND overs (same spots,
no EV filter) and the books' cut per type, to tell model skill from pricing."""
import json, collections
split = lambda d: "DEV" if d < "2026-11-25" else "VALID" if d < "2026-12-12" else "TEST"
def load(cell):
    out = []
    for run, keep in (("run_old", lambda d: d < "2026-12-12"), ("run_new", lambda d: d >= "2026-12-12")):
        for l in open(f"audit/rolex/combos/{run}/bets_{cell}_5m.jsonl"):
            b = json.loads(l)
            if keep(b["date"]) and b.get("u") is not None and b["side"] == "over":
                out.append(b)
    return out
M, B = load("MODEL"), load("BLIND")
MK = ("points", "rebounds", "assists", "threes", "pra", "pts_reb", "pts_ast", "reb_ast")
def f(s):
    if not s: return "   0               "
    return f"{len(s):5d} {100*sum(x['u'] for x in s)/len(s):+6.1f}% w{100*sum(x['win'] for x in s)/len(s):3.0f}%"
def hold(s):
    v = [1/x["over"] + 1/x["under"] - 1 for x in s if x.get("over") and x.get("under")]
    return f"{100*sum(v)/len(v):4.1f}%" if v else "  -  "
print(f"{'':9s} {'MODEL overs  DEV':>20s} {'VALID':>20s} {'TEST':>20s} | {'ALL':>20s} | BLIND overs all     | books' cut")
for grp, mks in (("SINGLES", MK[:4]), ("COMBOS", MK[4:])):
    for mk in mks + (grp,):
        sel = (lambda b: b["market"] in mks) if mk == grp else (lambda b, mk=mk: b["market"] == mk)
        s = [b for b in M if sel(b)]
        print(f"{mk:9s} " + " ".join(f"{f([b for b in s if split(b['date']) == sp]):>20s}" for sp in ("DEV", "VALID", "TEST"))
              + f" | {f(s):>20s} | {f([b for b in B if sel(b)]):>20s} | {hold([b for b in B if sel(b)])}")
    print()
