import json, collections, random
rows=json.load(open("audit/rolex/why/rows.json"))
kinds=lambda x:{s[0] for s in x["spots"]}
du=lambda x:(x["usg1"]-x["usg0"]) if x["usg1"] is not None and x["usg0"] is not None else 0
F=lambda x:kinds(x)!={"teammate_back"} and (abs(du(x))>=2 or kinds(x)&{"new_starter","to_bench","self_back"})
pool=[x for x in rows if F(x) and x["side"]=="over" and x["min"]>=20]
RANK={"ev":lambda x:-x["ev"],
      "line_vs_L10":lambda x:x["line"]/x["last10"],
      "gap%":lambda x:-(x["mu"]-x["line"])/max(x["line"],.5),
      "ev+line":lambda x:-x["ev"]+x["line"]/x["last10"],
      "random":lambda x:random.random()}
def top(rs,k,n=5):
    by=collections.defaultdict(list)
    for x in rs: by[x["date"]].append(x)
    out=[]
    for d,v in by.items():
        seen=set()
        for x in sorted(v,key=k):
            if x["pid"] in seen: continue      # one bet per player per night
            seen.add(x["pid"]); out.append(x)
            if sum(1 for y in out if y["date"]==d)>=n: break
    return out
def r(rs): return f"n={len(rs):4d} win {100*sum(x['win'] for x in rs)/len(rs):4.1f}% ROI {100*sum(x['u'] for x in rs)/len(rs):+6.1f}%"
random.seed(1)
print("pool (FOCUS overs, proj min>=20):",r(pool), "| A",r([x for x in pool if x['half']=='A']),"| B",r([x for x in pool if x['half']=='B']))
for name,k in RANK.items():
    t=top(pool,k)
    print(f"top5 by {name:12s} A {r([x for x in t if x['half']=='A'])} | B {r([x for x in t if x['half']=='B'])}")

t=top(pool,RANK["ev"])
by=collections.defaultdict(list)
for x in t: by[x["date"]].append(x["u"])
ds=list(by); random.seed(7); bs=[]
for _ in range(2000):
    s=[u for d in random.choices(ds,k=len(ds)) for u in by[d]]; bs.append(100*sum(s)/len(s))
bs.sort(); print(f"\nTOP5 by ev, all: {r(t)}  90% CI {bs[100]:+.1f}..{bs[1900]:+.1f}  beat close {100*sum(x.get('beat')==1 for x in t)/len(t):.0f}%  bets/night {len(t)/len(ds):.1f}")
seg=collections.defaultdict(list)
for x in t: seg[x["market"]].append(x)
for k,v in sorted(seg.items()): print(f"  {k:9s} {r(v)}")
print("\nWHY the top picks lost:")
L=[x for x in t if not x["win"]]; W=[x for x in t if x["win"]]
def reason(x):
    if x["amin"]<0.75*x["min"]: return "played far fewer minutes (<75% of proj)"
    if abs(x["margin"])>=20: return "blowout (20+), normal minutes"
    if x["pf"]>=5: return "foul trouble"
    if x["actual"]>=x["line"]-1: return "missed by 1 or less"
    return "had the minutes, didn't produce"
c=collections.Counter(reason(x) for x in L)
for k,v in c.most_common(): print(f"  {k:42s} {v:3d}  ({100*v/len(L):.0f}% of losses)")
print("\nwinners vs losers (averages):")
for nm,g in (("won",W),("lost",L)):
    m=lambda f:sum(f(x) for x in g)/len(g)
    print(f"  {nm:5s} proj min {m(lambda x:x['min']):.1f} real {m(lambda x:x['amin']):.1f} | usage proj {m(lambda x:x['usg1'] or 0):.1f} real {m(lambda x:x['usg_act']):.1f} | margin {m(lambda x:abs(x['margin'])):.1f} | line moved our way {100*m(lambda x:x['lm']>0):.0f}% against {100*m(lambda x:x['lm']<0):.0f}%")
json.dump(t,open("audit/rolex/why/top5_bets.json","w"),indent=0)
