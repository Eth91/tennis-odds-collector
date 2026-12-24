# Big last game: what to show (written before any result, 2026-11-30)

The user wants Pickz to flag a player whose last game was unusually big in points, rebounds or assists. Their example
is Jusuf Nurkic. On 11/27, his first game back this season, he had 11 assists in 17.8 minutes against a line of about
2.5-3.5. On 11/29 the line was 4.5 and he had 13.

The tab gets built either way: it is a research tool, not a bet signal. This test only decides how the list is ordered
and what its caption says about the next game.

## Big game (fixed)
- Base: his games before it, this season and last, the latest 40, 10 or more of them, minutes > 0. Average and SD.
- Big: x >= average + 2 SD, and x - average >= 8 points / 5 rebounds / 4 assists.
- Nurkic's 11 assists must qualify. If it does not, I say so here before changing anything.

## Test
- Data: 2023-24 and 2024-25 regular season; main line at tip (FanDuel / DraftKings, nba_roles_l3.tip_lines).
- Event: his next game, same season, within 10 days, with a tip line in that stat.
- Measured: how often the over hits, against the no-vig chance; return at the better of the two over prices; result
  minus line; and how often he reaches 1.5x and 2x the line (the user's ladder), against a control.
- Control: the same stat, season and line, where his previous game was not big, weighted to the big games' lines.
- Intervals: bootstrap by date.

## Slices (fixed)
- Stat: points, rebounds, assists.
- Why: Back (one of his first 3 games of the season, or 14+ days since his last game), else Minutes (6+ over his
  average), else Shots (points only, 5+ FGA over his average), else Plain.
- Line lag, where the big game had a line too: tonight's line moved less than 1 (rebounds, assists) or 2 (points), or more.
- Beat his own line: x >= 2x that game's line, or not.

## Rule
- A slice goes to the top of the list only if its over beats the no-vig chance by 3+ points in BOTH seasons with 75+
  events in each. Otherwise the list is ordered by how unusual the game was (z).
- With this many slices, one can pass by luck. Anything that passes is a lead, not an edge, and the page says so.
- The caption states the all-slices result, good or bad.

## Result (2026-11-30, result.20261130.json)
3,537 big games with a next-game tip line, 2023-25. **Nothing passes: by tip, the books have priced the big game.**

| slice | n | over | no-vig | gap (95%) | return |
|---|---|---|---|---|---|
| all | 3,537 | 48.3% | 49.1% | -0.8% (-2.5, +0.9) | -6.4% |
| points | 1,573 | 49.5% | 49.4% | +0.1% (-2.5, +2.7) | -4.8% |
| rebounds | 1,103 | 48.2% | 48.9% | -0.7% (-3.5, +2.3) | -6.0% |
| assists | 861 | 46.3% | 49.1% | -2.7% (-6.1, +0.7) | -9.9% |
| line moved little | 2,090 | 50.9% | 49.9% | +1.0% (-1.1, +3.2) | -2.9% |
| line moved (1+ reb/ast, 2+ pts) | 1,020 | 44.7% | 47.8% | -3.1% (-6.2, +0.3) | -10.9% |

- **Line lag:** it has the widest spread of any split, and it points the way the user describes. A line that barely moved
  does better than one that already jumped. It is not proven: the gap by season is -0.4% / +2.4%, and every return is
  negative.
- **Ladder:** where the line moved little, the next game reached 1.5x the line 19.6% of the time, against 16.2% for the
  control. 2x was 6.0% against 5.5%. The control matches the stat, season and line but not the player, and this data has
  no alt prices, so it says nothing about profit.
- **Not tested:** openers (the user's bet came hours before tip) and alt-line prices.

**On the page:** ordered by how unusual the game was (z), with his line for the big game and tonight's side by side.
Nothing is called a bet.

## Amendment 1 (2026-11-30, after the result above, before its own run)
- **Why:** Nurkic's 11 assists on 11/27 do qualify, but only just (2 SD bar 10.86: average 4.83, SD 3.02). The user
  remembered the game as 10 assists, which would have missed, because he had a few 10+ games in a bigger role last
  season. A 10 against a 3.5 line is exactly what the user wants to see.
- **Change:** a game also counts when he at least doubled that game's line (closing main line) and beat it by the same
  8 points / 5 rebounds / 4 assists.
- **This was picked after seeing the first result.** The same test is rerun on the wider rule and both results are kept
  (`--or-line`). The page's caption uses the wider rule's numbers, because that is what the page lists. The order
  (by z) and the pass rule do not change.

## Amendment 1 result (result_amend1.20261130.json)
4,286 big games. Same conclusion: **nothing passes.**

| slice | n | over | no-vig | gap (95%) | return |
|---|---|---|---|---|---|
| all | 4,286 | 48.6% | 49.2% | -0.5% (-2.0, +0.9) | -5.9% |
| line moved little | 2,433 | 51.4% | 50.0% | +1.4% (-0.6, +3.5) | -2.2% |
| line moved (1+ reb/ast, 2+ pts) | 1,426 | 45.2% | 47.8% | -2.6% (-5.6, +0.4) | -9.9% |

The line-lag split is still the widest with enough games, and it is still unproven. The first rule's run reproduces
byte for byte.
