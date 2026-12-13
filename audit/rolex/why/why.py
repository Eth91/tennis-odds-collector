"""Why ROLEX bets win and lose. Read-only on run1 bets + box scores."""
import json, sqlite3, sys, statistics as st
from collections import defaultdict
BOX = "/Users/ethandown/nba-engine-data/vm_backup_20261212/nba_matchup.20261212.sqlite"
src = sys.argv[1] if len(sys.argv) > 1 else "audit/rolex/run1/bets_MODEL_5m.jsonl"
bets = [json.loads(l) for l in open(src)]
db = sqlite3.connect(BOX)
pg = {(g, p): r for g, p, *r in db.execute(
    "select gid,pid,min,pts,reb,ast,fg3m,fga,fg3a,fta,tov,pf,starter,team from player_games")}
gm = {g: (h, a, hp, ap) for g, h, a, hp, ap in db.execute("select gid,home,away,home_pts,away_pts from games")}
STAT = {"points": 1, "rebounds": 2, "assists": 3, "threes": 4}
rows = []
for b in bets:
    r = pg.get((b["gid"], b["pid"]))
    if not r: continue
    amin = r[0] or 0.0
    h, a, hp, ap = gm[b["gid"]]
    margin = (hp - ap) if b["team"] == h else (ap - hp)
    rate = b["mu"] / b["min"] if b["min"] else 0
    cf = rate * amin                      # projection re-run with the real minutes
    over = b["side"] == "over"
    p = (b["ev"] + 1) / b["price"]
    cl_line = (b.get("close") or [b["line"]])[0]
    lm = (cl_line - b["line"]) * (1 if over else -1)   # +: line moved our way after bet
    rows.append(dict(b, amin=amin, min_err=amin - b["min"], margin=margin, pf=r[10],
        fga=r[6], fta=r[8], usg_act=(r[6] + .44 * r[8] + r[9]) / amin * 36 if amin else 0,
        cf=cf, cf_ok=(cf > b["line"]) == over, p=p, lm=lm, gap=(b["mu"] - b["line"]) * (1 if over else -1),
        half="A" if b["date"] < "2026-11-17" else "B"))

def roi(rs): return 100 * sum(x["u"] for x in rs) / len(rs) if rs else float("nan")
def line(name, rs):
    if not rs: return
    print(f"  {name:34s} n={len(rs):5d} win={100*sum(x['win'] for x in rs)/len(rs):5.1f}% "
          f"ROI={roi(rs):+6.1f}%  A={roi([x for x in rs if x['half']=='A']):+6.1f}% B={roi([x for x in rs if x['half']=='B']):+6.1f}%")
def seg(title, key):
    print(title); d = defaultdict(list)
    for x in rows: d[key(x)].append(x)
    for k in sorted(d, key=str): line(str(k), d[k])

print(f"{src}: {len(rows)} bets joined to box of {len(bets)}")
line("ALL", rows)

# --- WHY: decompose each result
print("\n== Why each bet won/lost ==")
def why(x):
    over = x["side"] == "over"
    if x["amin"] < 1: return "1 DNP / scratched"
    if x["min"] >= 18 and x["amin"] < 0.6 * x["min"]: return "2 minutes collapse (<60% proj)"
    if x["cf_ok"] != x["win"]: return "3 minutes swung it"        # right/wrong only because of minutes
    return "4 rate/variance decided it"
d = defaultdict(lambda: [0, 0])
for x in rows: d[why(x)][x["win"]] += 1
for k in sorted(d): l, w = d[k]; print(f"  {k:34s} won {w:5d} lost {l:5d}  win {100*w/(w+l):5.1f}%")

print("\n== Minutes accuracy (proj vs actual, played >0) ==")
pl = [x for x in rows if x["amin"] > 0]
for s in ("over", "under"):
    e = [x["min_err"] for x in pl if x["side"] == s]
    print(f"  {s}: mean err {st.mean(e):+.2f} min, MAE {st.mean(map(abs,e)):.2f}")
for sp in ("teammate_out","teammate_back","self_back","new_starter","to_bench","limit"):
    e = [x["min_err"] for x in pl if any(s[0]==sp for s in x["spots"])]
    if e: print(f"  {sp:14s} n={len(e):5d} mean err {st.mean(e):+.2f}  MAE {st.mean(map(abs,e)):.2f}")

print("\n== Calibration: model p vs actual win ==")
for lo, hi in ((0,.55),(.55,.6),(.6,.65),(.65,.7),(.7,1)):
    rs = [x for x in rows if lo <= x["p"] < hi]
    if rs: print(f"  p {lo:.2f}-{hi:.2f}: n={len(rs):5d} model {100*st.mean(x['p'] for x in rs):5.1f}%  actual {100*sum(x['win'] for x in rs)/len(rs):5.1f}%  ROI {roi(rs):+6.1f}%")

seg("\n== EV bucket ==", lambda x: min(int(x["ev"] * 20) * 5, 30))
seg("\n== Market x side ==", lambda x: f"{x['market']:9s} {x['side']}")
seg("\n== Spot (first) ==", lambda x: x["spots"][0][0])
seg("\n== Line moved after bet (+ = our way) ==", lambda x: "toward us" if x["lm"] > 0 else ("against" if x["lm"] < 0 else "same line"))
seg("\n== Projected minutes ==", lambda x: "a <20" if x["min"] < 20 else "b 20-28" if x["min"] < 28 else "c 28-34" if x["min"] < 34 else "d 34+")
seg("\n== Price ==", lambda x: "fav <1.8" if x["price"] < 1.8 else "even 1.8-2.0" if x["price"] < 2.0 else "plus 2.0+")
seg("\n== Projection gap mu-line (our side) ==", lambda x: "a <0.5" if x["gap"] < .5 else "b 0.5-1.5" if x["gap"] < 1.5 else "c 1.5-3" if x["gap"] < 3 else "d 3+")
seg("\n== Final margin (blowouts) ==", lambda x: f"{x['side']} " + ("blowout 20+" if abs(x["margin"]) >= 20 else "close <20"))
seg("\n== Book ==", lambda x: x["book"])
seg("\n== Usage change usg1-usg0 ==", lambda x: "n/a" if x["usg1"] is None or x["usg0"] is None else "down 2+" if x["usg1"]-x["usg0"] <= -2 else "flat" if x["usg1"]-x["usg0"] < 2 else "up 2+")
json.dump(rows, open("audit/rolex/why/rows.json", "w"))
