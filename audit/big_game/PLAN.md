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
