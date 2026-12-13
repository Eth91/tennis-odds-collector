import json, collections
rows=json.load(open("audit/rolex/why/rows.json"))
kinds=lambda x:{s[0] for s in x["spots"]}
du=lambda x:(x["usg1"]-x["usg0"]) if x["usg1"] is not None and x["usg0"] is not None else 0
F=lambda x:kinds(x)!={"teammate_back"} and (abs(du(x))>=2 or kinds(x)&{"new_starter","to_bench","self_back"})
fo=[x for x in rows if F(x)]
def r(rs): return f"n={len(rs):4d} win {100*sum(x['win'] for x in rs)/len(rs):4.1f}% ROI {100*sum(x['u'] for x in rs)/len(rs):+6.1f}%" if rs else "n=   0"
def seg(t,key,rs=fo):
    print(t); d=collections.defaultdict(list)
    for x in rs: d[key(x)].append(x)
    for k in sorted(d,key=str):
        v=d[k]; print(f"  {str(k):26s} {r(v)} | A {r([x for x in v if x['half']=='A'])} | B {r([x for x in v if x['half']=='B'])}")
seg("side x market",lambda x:f"{x['side']} {x['market']}")
ov=[x for x in fo if x["side"]=="over"]
seg("OVERS usage change",lambda x:"usg +4" if du(x)>=4 else "usg +2..4" if du(x)>=2 else "usg <2" ,ov)
seg("OVERS minutes change (proj-base)",lambda x:"min +4" if x["min"]-x["base_min"]>=4 else "min +1..4" if x["min"]-x["base_min"]>=1 else "min ~0/down",ov)
seg("OVERS price",lambda x:"fav <1.8" if x["price"]<1.8 else "1.8-2.0" if x["price"]<2 else "2.0-2.5" if x["price"]<2.5 else "2.5+",ov)
seg("OVERS projected min",lambda x:"<20" if x["min"]<20 else "20-28" if x["min"]<28 else "28+",ov)
seg("OVERS ev",lambda x:"5-15" if x["ev"]<.15 else "15-30" if x["ev"]<.3 else "30+",ov)
seg("OVERS spot",lambda x:",".join(sorted(kinds(x))),ov)
seg("OVERS line vs last10 (line/last10)",lambda x:"line<=0.9*L10" if x["line"]<=.9*x["last10"] else "0.9-1.1" if x["line"]<=1.1*x["last10"] else ">1.1",ov)
seg("OVERS time news->tip unknown; news hour UTC",lambda x:"early(<18)" if x["news_at"][11:13]<"18" else "late",ov)
seg("OVERS book",lambda x:x["book"],ov)
