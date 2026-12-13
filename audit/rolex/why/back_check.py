"""For teammate_back bets: did the 'returning' teammate actually play? (who the model counted as back at bet time)"""
import json, sys
from collections import Counter, defaultdict
sys.path.insert(0, ".")
import nba_rolex as R
D = "/Users/ethandown/nba-engine-data/vm_backup_20261212/"
rows = R.load_box(D + "nba_matchup.20261212.sqlite", "2026-27")
h = R.Hist(rows)
reps = R.Reports(D + "nba_news.20261212.sqlite")
why = {(x["gid"], x["pid"], x["market"], x["side"]): x for x in json.load(open("audit/rolex/why/rows.json"))}
c = Counter(); roi = defaultdict(list); status = Counter()
for b in why.values():
    if not any(s[0] == "teammate_back" for s in b["spots"]): continue
    rep = reps.at(b["date"], b["team"], b["news_at"])
    out = {p for p, s in rep.items() if s in ("Out", "Doubtful")}
    box = h.box[(b["gid"], b["team"])]
    for x in h.rotation(b["team"], b["date"]):
        if x == b["pid"] or x in out: continue
        if not h.return_game(b["team"], b["date"], x): continue
        played = x in box and box[x]["min"] > 0
        st = rep.get(x, "not listed")
        status[(st, played)] += 1
        k = "returner played" if played else "returner DID NOT play"
        c[k] += 1; roi[k].append(b)
print("returner report status at bet time x played:")
for k, v in sorted(status.items(), key=lambda t: -t[1]): print("  ", k, v)
for k, v in roi.items():
    vv = list({id(x): x for x in v}.values())
    print(f"{k:24s} bets {len(vv):5d} ROI {100*sum(x['u'] for x in vv)/len(vv):+5.1f}%  "
          f"proj {sum(x['min'] for x in vv)/len(vv):.1f} actual {sum(x['amin'] for x in vv)/len(vv):.1f}")
