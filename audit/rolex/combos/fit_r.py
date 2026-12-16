"""Negative binomial size r for each market from the v3 projection on 2025-26 (hindsight active list, as nba_rolex.fit),
singles too as a check against nba_role.NB_R. MLE over a grid."""
import json, math, sys
sys.path.insert(0, ".")
import nba_rolex as R
NR = R.NR
R.URI = "immutable=1"
MDB = "/Users/ethandown/nba-engine-data/vm_20261216/nba_matchup.copy.sqlite"
GL = "/Users/ethandown/nba-engine/nba_gamelogs.sqlite"
rows = R.load_box(MDB, "2025-26")
groups = R.groups_of(rows)
for r in R.prior_rows(GL, NR.PREV["2025-26"]):
    groups.setdefault(r["pid"], None)
priors = NR.Priors(R.prior_rows(GL, NR.PREV["2025-26"]), dict(groups))
h = R.Hist(rows)
MK = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes": ("fg3m",),
      "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast")}
pairs = {k: [] for k in MK}
for team, games in h.team_games.items():
    for date, gid in games:
        b = h.box[(gid, team)]
        played = {p for p, r in b.items() if r["min"] > 0}
        if len(h.before(team, date)) < 5:
            continue
        pr = R.project(h, priors, groups, team, date, played, h.rotation(team, date) - played)
        for p in played:
            if p in pr and pr[p]["min"] >= 15:
                for k, cs in MK.items():
                    pairs[k].append((sum(pr[p][c] for c in cs), sum(b[p][c] for c in cs)))
def ll(r, xs):
    s = 0.0
    for mu, y in xs:
        mu = max(mu, 1e-3); y = int(round(y))
        s += math.lgamma(y + r) - math.lgamma(r) - math.lgamma(y + 1) + r * math.log(r / (r + mu)) + y * math.log(mu / (r + mu))
    return s
out = {}
for k, xs in pairs.items():
    grid = [x / 4 for x in range(4, 400)]
    lo, hi = 1.0, 200.0
    for _ in range(40):                                   # golden-ish ternary search on the concave log-likelihood
        a, b_ = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if ll(a, xs) < ll(b_, xs): lo = a
        else: hi = b_
    out[k] = round((lo + hi) / 2, 3)
    print(f"{k:9s} n={len(xs):6d}  r={out[k]:7.3f}  mean mu {sum(m for m, _ in xs)/len(xs):5.1f} actual {sum(y for _, y in xs)/len(xs):5.1f}")
json.dump(out, open("audit/rolex/combos/nb_r_2025_26.json", "w"), indent=1)
print("nba_role.NB_R:", NR.NB_R)
