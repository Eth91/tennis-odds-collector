# PRE-REGISTRATION: ROLEX, role changes bet at the first line after the news (games 1-3)

Written 2026-12-12, before any 2026-27 price, close or result was read by this test. The only thing run so far is
the 2025-26 fit below (box scores only, no lines).

## The user's thesis (2026-12-12)
"Build me a betting model that predicts players' usage for that game using their projected minutes; only bet on
players whose usage likely goes up or down due to an injury or elevated role, or they have less of a role for any
reason like coach's decision or injury, a guy returns from injury on a minutes limit etc. Most of this info can be
received from Underdog NBA. That's the main way to make money in the NBA: betting on elevated roles before they
change, usually possible in the first game with the role change, then the second, then the third. After that the
books have mostly adjusted."

## What earlier tests did not cover
Roles L3, next-man-up and the injury-reaction tests all priced at the tip line (or tested stale lines without a
model). ROLE_OPEN bets only openers posted after an Out report (17 forward bets in 7 weeks). This test prices every
role change at the first line **after the news**, for the event types the user named, with a minutes x usage model.

## Data (copies of the VM's 2026-12-12 nightly backup, sha256 checked)
- Lines: `nba_lines` change log, FanDuel and DraftKings, 2026-10-22 .. 2026-12-12. Markets: points, rebounds,
  assists, threes (the four with a fitted negative-binomial dispersion).
- News: the official injury report every 15 minutes (`nba_news.snapshots`), Underdog's out/doubtful items
  (`news_items`, source x) and the raw @UnderdogNBA log (lineup alerts, minutes limits).
- Box scores: `nba_matchup.player_games` (2025-26 for the fit, 2026-27 for history and grading, to 2026-12-10).

## The projection (`nba_rolex.py`)
1. **Base:** `nba_role.project` v3 (ROLE_OPEN's model): minutes from his last 5 games, the minutes of tonight's
   absent rotation players spread by minutes and position, a WOWY blend, team volume conserved. Rates blend this
   season with 2025-26.
2. **Who is in:** players who played for the team in its last 10 games, plus any rotation player back from an
   absence, minus every player listed Out or Doubtful on the latest report at the moment (or posted out by Underdog).
3. **Role corrections, fit on 2025-26** (minutes: actual minus v3, `audit/rolex/fit_2025_26.json`), added to his
   projected minutes, volume scaled with them, when the event is known at the moment:

   | event (games 1-3) | base < 15 min | 15-25 | 25+ |
   |---|---|---|---|
   | new starter (Underdog lineup alert), j1 / j2 / j3 | +8.3 / +6.3 / 0 (n 11) | +2.8 / +2.1 / +1.7 | 0 / +0.4 / -0.6 |
   | sent to the bench after >= 3 starts, j1 / j2 / j3 | 0 (n < 30) | -3.0 / -3.1 / -2.1 | -4.4 / -3.8 / -3.2 |

   Back from an absence (>= 2 games missed): j1 -0.4 / -0.9 / -1.8 for 2-4 / 5-9 / 10+ missed; j2 +0.6 / +0.9 / -0.5;
   j3 +1.5 / +1.1 / +1.3. Buckets with n < 30 get 0.
4. **Minutes limit** (Underdog post naming him, not a "no minutes limit" post): his minutes become the stated number
   (a range's midpoint) or, with no number, 75% of his projection (an assumption, not fit). A minutes limit applies
   to games 1-3 only if a post is found for that game.
5. **Usage** (shown and logged, not a separate input): shot usage = (FGA + 0.44 FTA) per minute over the team's,
   x 20, before and after the event.

## The spots (B = the player bet)
At a moment t, B is in a spot if any of these is known at t and is game 1, 2 or 3 of it:
- **teammate_out:** a rotation teammate (>= 17 min over >= 3 games) Out/Doubtful, absence game n <= 3.
- **teammate_back:** a rotation teammate who missed >= 2 straight games is in (not Out/Doubtful on a report for
  tonight that lists the team), his return game j <= 3.
- **self_back:** B himself, return game j <= 3.
- **new_starter / to_bench:** from tonight's Underdog lineup alert (posted before tip).
- **limit:** an Underdog minutes-limit post for B tonight.

**Role direction:** the projection of the market's stat vs B's mean in his last 10 games: >= 8% above is up,
>= 8% below is down, else no spot.

## The moments
For each team-game: every report mark for that game date, every Underdog out item, lineup alert and limit post for
the team or its players, and each book's opener. At each moment t the projection is recomputed with what is known
at t. **The bet price is the book's main rung at t + 5 minutes** (a phone ping and a person betting), or its first
two-sided main rung after that if none is up. Also reported: + 0 and + 15 minutes.

## The bets
- **MODEL (primary):** B in a spot, the side matches the role direction (up = over, down = under), and the model's
  P(side) x price - 1 >= 5% (negative binomial, `nba_role.NB_R`). The first moment that fires, per
  (game, player, market, side); FanDuel or DraftKings, whichever has the higher EV at that moment.
- **BLIND (the user's heuristic, secondary):** B in a spot with a direction, the direction's side, no EV filter,
  first moment, best price of the two books.
- A player who does not play is void (as the books do).

## Measures
- **ROI** at the bet price, flat 1 unit; win rate.
- **Beat the close:** the same book's main rung at tip: an over beats the close if the closing line is higher, or
  the same line with a higher no-vig over probability (mirror for unders). Ties reported apart.
- **ROI at the close:** the same side at the tip's main rung, graded at that line (what earlier tests found priced).
- 90% intervals by resampling game dates (2,000 reps).
- Splits: spot type, game j (1/2/3), side, book, market, delay.

## Verdict (MODEL, + 5 minutes)
- **PASS:** beat-the-close rate's 90% lower bound > 50%, AND ROI > 0, AND ROI > ROI at the close. Then it goes to
  a forward paper test with phone pings before any real money.
- **PROMISING:** beat-the-close lower bound > 50% but ROI <= 0 (prices move our way; too few bets to show profit).
- **FAIL:** otherwise.
BLIND is judged by the same lines and reported, but cannot pass the test on its own.

## Honest limits, stated now
- Seven weeks (about 350 games). A few hundred bets give an ROI interval of about +/-10%: only a large edge shows.
- Underdog news is reconstructed from the log's timestamps (the VM's read time, seconds to minutes after posting).
- The 2026-27 season was already examined by ROLE_OPEN's forward record (17 bets) and Pickz pages; nothing here was
  tuned on it.
- Rebound and assist roles also depend on who plays center / handles the ball; the model only knows minutes,
  position groups and WOWY.

## Result (2026-12-12, run on the 2026-12-12 backup: 341 games, 2026-10-22 .. 2026-12-10)
`audit/rolex/run1/` (bets per cell, `result.json`).

| cell (+5 min) | bets | win | ROI (90%) | beat close (90%) | ROI at close | verdict |
|---|---|---|---|---|---|---|
| MODEL | 5,071 | 52.8% | **+2.0%** (-0.2, +4.0) | 66.3% (64.7, 67.9) | +1.6% | PASS by the registered lines |
| BLIND | 7,848 | 52.8% | -0.6% (-2.5, +1.2) | 62.2% | -0.8% | PROMISING |

+0 min: MODEL +2.1%; +15 min: +1.3%. Splits (MODEL, not evidence): teammate_out +4.3% (2,753), teammate_back
+0.5% (2,714), self_back +6.8% (354), new_starter +9.9% (168), to_bench +16.5% (128); overs +5.6% (1,736), unders
+0.2% (3,335); j1/j2/j3 +2.1/+2.2/+1.7%.

## Exploratory control, added after the result (not registered)
The same rules on players with **no** spot at the same moments (`nba_rolex.py placebo`, `audit/rolex/placebo/`):
MODEL 3,308 bets, ROI **-2.7%** (-4.8, -0.4), beat close **61.3%**; BLIND -3.2%, beat close 58.4%.

**Reading.**
- The registered beat-the-close bar was weaker than intended: the model's direction beats the close about 61% of the
  time with no role news at all (lines drift toward recent-form projections). Role spots add about 5 points of
  beat rate (66% vs 61%) and about 4.7 points of ROI (+2.0% vs -2.7%).
- ROI at the bet price is only 0.5 points above ROI at the close: the line moves are small, so being early buys
  little. Most of the gain over the control would still have been there at the close in this sample, which the
  2023-25 tip-line tests (ROLE_OPEN Test B, Roles L3) did not find.
- The ROI interval includes 0. Seven weeks; bets are correlated within games.
- Overall: PASS on paper, weak in substance. Next step per the registration is a forward paper test, no money.

## Review of run1: why bets win and lose (2026-12-12, after the result; exploratory)

Everything below was found by looking at run1's results, so none of it counts as a test. Only a forward test can confirm it.
Scripts: `audit/rolex/why/why.py` (joins each bet to its box score) and `audit/rolex/why/back_check.py`. Halves: A = Oct 22–Nov 16, B = Nov 17–Dec 10.

- **Overconfident.** The model's win chance runs 50–77%, but actual wins stay at 46–56% whatever the model says.
- **Phantom minute cuts.** When the model cuts a player's minutes (not a bench move), he loses 0–7% of the cut in reality (A: −3.9 model vs −0.0 real; B: −4.8 vs −0.3). Boosts come about 65% true in both halves. Teammate-back cuts are the bulk of this: model −4.3, real −0.1. In about 22% of teammate-back bets, the "returning" teammate did not play (ROI −5.9%).
- **v2 (`test2`, KEEP_UP 0.65, cuts dropped, win chance shrunk toward the no-vig price by W) is not better.** MODEL +5m:

  | W | Bets | ROI |
  |---|---|---|
  | 1.0 | 3,807 | −0.1% |
  | 0.5 | 2,264 | +0.4% |
  | 0.3 | 843 | +1.3% |

  More accurate minutes did not mean more profit.
- **What made the money:**

  | Group | Bets | ROI (90% CI) | Beat close | A | B |
  |---|---|---|---|---|---|
  | Bets whose only spot is teammate_back | 1,906 | −2.4% | | | |
  | FOCUS (drop teammate_back-only; need usage ±2 or a new_starter / to_bench / self_back spot) | 1,837 | +6.8% (+2.5, +11.0) | 60% | +8.6% | +5.1% |
  | FOCUS overs | 917 | +9.8% (+4.0, +15.6) | | +9.5% | +10.0% |
  | FOCUS unders | 920 | +3.8% (−1.9, +8.8) | | | |
- **Warning from the control.** Players with no role change whose projected usage moves 2+ also made money: overs +8.8% (864 bets), unders +3.1%. So the FOCUS edge may be "projected usage up → over", not the news.

### TOP5 (2026-12-12, exploratory)
- **Rule.** Take FOCUS overs where projected minutes are 20 or more. Each night, keep the 5 with the highest model EV, one per player.
- **How the ranking was chosen.** Several rankers were compared on half A; EV ranked best there (+26.3% ROI).
- **Half B result.** EV ranking: 96 bets, +11.7%. Five random picks from the same pool: +6.8%.
- **All dates.** 175 bets (4.7 a night), 58.3% wins, ROI +18.3% (90% CI +5.8 to +30.8), beat the close 68%.
- **Why picks lost:** didn't produce despite normal minutes 38%, played under 75% of projected minutes 26%, lost by 1 or less 23%, blowout 12%.
- Script: `audit/rolex/why/top5.py`.

## Live rule: forward paper test (frozen 2026-12-12, before any live pick)
A best-of-night top 5 can't be known live, so the live rule uses a fixed cutoff instead: **EV ≥ 20%**. On run1 that averages 5.7 picks a night.

| | Half A | Half B |
|---|---|---|
| At the bet price | +27.3% | +9.0% |
| At the closing price | +22.6% | +3.7% |

The edge fades toward tip, so each pick is pinged the moment it qualifies.

**Rule:**
- A role spot that is not only a teammate coming back.
- Usage moves 2+, or a new_starter, to_bench or self_back spot.
- OVER only.
- Projected minutes 20 or more.
- Projection at least 8% above the last-10 average.
- Best FanDuel or DraftKings main line with EV ≥ 20%.
- One pick per player per night.

**How it runs:** `rolex_live.py` runs on the VM every 5 minutes. It reads the board (current lines), the official report, Underdog outs and lineups, and box scores, and logs to `rolex_picks.jsonl`. Grading runs each morning; a void counts as no bet. Stakes are 1 unit flat, paper only.

**Check point:** after about 100 picks (roughly 3–4 weeks), compare ROI and the close-line rate with run1's half B. Expect about +9% at best; around 0% means the edge was the backtest's luck.

**Known gap at start:** the Underdog X cookie expired on 2026-12-11, so there are no lineup or out posts until the user refreshes it. Until then, spots come from the official report only.

## Selection v2 (written 12-16, before any of these splits is looked at)

Why: the live rule went 3-8 and a replay of 12-12..12-15 with the backtest code went 6-9: the post-hoc FOCUS rule does
not hold. The 12-14 losses had plain reasons (assists bet when the absent man was not a passer, a guard's rebounds off a
usage bump, a star ball handler back, a player losing his minutes). These rules put them in numbers.

Pool: every MODEL +5m bet (EV >= 5%, first sighting after news), run1 (to 12-11) + replay (12-12..12-15), one per
player-night-market. Features rebuilt from the news and box scores as of the bet (reports at news_at; teammates' last-10
per-game stats before the date):
- vac: the bet stat's per-game volume of teammates out tonight (last 10 games they played); ret: the same for teammates back
- rank: the player's rank in that stat (last 10) among tonight's active players (1 = the team's leader)
- du: his projected usage change; mtrend: last-3 minutes minus last-10; late: minutes from bet to tip

Hypotheses (overs, then unders by the mirror):
- H1 stat vacancy: over only when vac >= 3 (ast), 4 (reb), 8 (pts), 1.5 (3PM) and ret < vac
- H2 inheritor: over only when rank <= 2 among active in the stat (after removing the absent)
- H3 not usage-down: du >= 0
- H4 minutes not falling: mtrend > -4
- H5 = H1 & H2 & H3 & H4, with EV >= 5% (no EV cut chosen on the data)
Splits: DEV dates < 11-25 (choose nothing beyond these five), VALID 11-25..12-11 (looked at once), TEST 12-12..12-15 +
the live first-sighting log (rolex_cands.jsonl) going forward. PASS for a rule: VALID ROI >= +3% on n >= 40 and better
than all pool bets of the same side on VALID; the forward log then decides (300 bets, as the lab gate).

### Selection v2 results (12-16)
DEV (to 11-24) overs: ALL 1220 +4.6%, LIVE 206 +23.2% (chosen on this data), H5 240 +12.8%.
VALID (11-25..12-11, looked at once) overs: ALL 516 +8.0%, LIVE 113 +2.3%, H1 468 +8.6%, H2 155 -5.1%, H3 387 +5.9%,
H4 509 +8.3%, H5 106 -6.0%. Unders: ALL -1.7%, H1 +2.9%, H3 -1.9%, H5 +1.4%.
TEST (12-12..12-15) overs: ALL 131 -2.9%, LIVE 19 -24.8%, H5 30 +1.4%; unders H5 64 +20.5% (small).
Verdict: H2, H3, H5 FAIL. H1 and H4 pass by the letter (+8.6%, +8.3% vs ALL +8.0%) but drop only ~10% of the pool:
no real selection. Every narrowing of the model's overs (LIVE, H5) did worse than taking them all out of sample.
Next: the forward first-sighting log (rolex_cands.jsonl, graded nightly) judges ALL model overs and any new rule;
VALID is spent.

---

## MINX: a context-aware minutes model (preregistered 2026-12-16, before any 2026-27 result is looked at)

**Why.** The live losses (12-13..12-15) were mostly playing-time misreads, not rate misreads: teammates whose
recent minutes were swollen by an absence (LaMelo back: Kuminga and Dosunmu), a starter losing the job (Graves),
a rotation shrinking. v3 bases minutes on his last 5 games whoever was missing then, and only *adds* for tonight's
absences; nothing takes minutes back when a teammate returns except the flat scale to 240.

**Model.** Minutes tonight, given he plays, from a ridge regression fit on 2025-26 only (nba_matchup, every team
game with 5+ earlier team games, hindsight active list = who played, absent = rotation players who did not).
Features, all from earlier games plus tonight's context:
- recent minutes: last game, last 3, last 5, last 10, season; v3's projection;
- **full-strength base**: each of his last 5 games' minutes less the v3 bump he got from the rotation teammates
  missing in that game, averaged; plus tonight's v3 bump from tonight's absences;
- **returning minutes**: minutes of teammates back tonight who missed games in his last 5 (same-position weighted);
- **role tonight**: projected starter (the Pickz lineups-v2 rule: last game's five, out removed, regulars back,
  filled by starts), his starts in the last 5, his season average as a starter and off the bench (shrunk);
- **blowout risk**: |expected margin| from point differentials before the date (+home), times starter;
- rest: back-to-back, days off; his own return (games back, games missed);
- crowding: the sum of the active rotation's base minutes.
Coefficients fixed after the 2025-26 fit; no refit on 2026-27.

**Tests on 2026-27 (10-20..12-15), all fixed now:**
- M1 (primary): minutes MAE, MINX vs the live projection (v3 + role fit), all player-games: MINX lower by >= 3%,
  and lower in each date third.
- M2: on the context subset (a teammate out or back tonight, a role change, his own return): lower by >= 5%.
- M3: point-in-time (injury report as of 30 min before tip, projected not actual starters): MINX still lower.
- B1 (bets, exploratory: these nights were already used for selection work): the live rule (all first-sighting
  overs, points/assists/threes, EV >= 5%) with MINX minutes vs v3 minutes on the same nights. Reported, not a gate.
- The gate that decides money: the forward log. If M1-M3 pass, the live picker switches its projection to MINX and
  keeps logging v3 beside it; the 300-bet forward gate applies to MINX picks.

### MINX results (2026-12-16) — FAIL, not switched on

Fit on 2025-26 (24,732 player-games; in-sample MAE 4.51 vs v3 4.69). Tested on 2026-27 (10-20..12-15):

| test | live (v3 + role fit) | MINX | gain | bar | |
|---|---|---|---|---|---|
| M1 all, who played known (live gets actual starters) | 4.32 | 4.26 | 1.4% | 3%, each third > 0 | FAIL (thirds 1.7/1.6/0.8) |
| M2 context subset (6,113 of 6,673: the definition was too broad) | 4.35 | 4.28 | 1.5% | 5% | FAIL |
| M3 point in time (report at 23:00 UTC, projected starters) | 4.70 | 4.54 | 3.4% | > 0 | pass (thirds 2.6/3.0/4.7) |

Where the minutes error is: close games with misses under 10 min still average 4.0 min (40% of games, 35% of
the error); misses of 10+ min (7.8% of games) are 22.5% of it; 20+ point finals 19.6%. Most of it is game noise.

B1 (exploratory, the live rule, overs on points/assists/threes, +5m, same nights):
v3 minutes 1,299 bets +7.0% (DEV +5.7 / VALID +9.7 / TEST +9.1); MINX minutes 1,124 bets +2.6% (+1.1 / +5.4 / +5.7).
Bets both take: 881, +3.7%; v3 only: 418, +14.0%; MINX only: 243, −4.6%. The better minutes forecast moves the
projection toward what the books already price, and the bets that survive are the ones where v3 disagreed with
the books. Decision: the live picker keeps v3. rolex_minx.py and the ROLEX_MINX switch stay for later forward use.
