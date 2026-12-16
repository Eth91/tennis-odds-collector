#!/usr/bin/env python3
"""ROLEX (NBA_ROLEX_PREREG.md): role changes priced at the first line after the news, games 1-3 of the change.

The projection is nba_role.project (v3: minutes from the last 5 games, absent players' minutes redistributed,
WOWY blend, team volume conserved), corrected for the role events the user named: a new starter, a starter sent
to the bench, a player back from an absence (minutes from 2025-26 residuals, `fit`), and a stated minutes limit.
Usage here is shot usage: (FGA + 0.44 FTA) per minute against the team's per minute, x 100 / 5.

    python3 nba_rolex.py fit  MATCHUP_DB GAMELOGS_DB OUT.json      # 2025-26 corrections (before the test)
    python3 nba_rolex.py test MATCHUP_DB GAMELOGS_DB LINES_DB NEWS_DB UNDERDOG_JSONL FIT.json OUT_DIR
"""
import bisect
import datetime as dt
import json
import os
import math
import random
import re
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nba_role as NR                                                         # noqa: E402

COLS = ("min", "fga", "fta", "fg3a", "fg3m", "reb", "ast", "pts", "tov")
ROT_MIN, ROT_GAMES = 17.0, 3                     # a rotation player (as ROLE_OPEN): >= 17 min over >= 3 games
URI = "immutable=1"                             # backtest reads frozen copies; live sets "mode=ro"
MAX_J = 3                                        # games 1-3 of a change
RET_MISSED = 2                                   # a return: >= 2 straight team games missed
LIMIT_FACTOR = 0.75                              # a stated minutes limit with no number: 75% of base (assumed)
MARKETS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
# combos (12-16, audit/rolex/combos): research only, behind ROLEX_COMBOS=1; NB size r fitted on 2025-26 (v3, fit_r.py)
COMBOS = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast")}
COMBO_R = {"pra": 7.414, "pts_reb": 6.442, "pts_ast": 6.040, "reb_ast": 11.664}
if os.environ.get("ROLEX_COMBOS"):
    MARKETS.update({k: k for k in COMBOS})


def add_combos(d):
    for k, cs in COMBOS.items():
        d[k] = sum(d.get(c) or 0.0 for c in cs)
    return d
DIR_PCT = 0.08                                   # role direction: projection >= 8% above / below his last 10
EV_MIN = 0.05
DELAYS = (5, 0, 15)                              # minutes from the news to the bet; 5 is primary
PLACEBO = False                                  # exploratory control: players with NO spot, same rules
V2 = False                                       # v2 (after run1 review): teammate-back minutes from 2025-26 fit
KEEP_UP = 0.65                                   #   minutes boost kept; cuts dropped unless benched / limit
W = 1.0                                          #   and win chance shrunk toward the book's: W*model + (1-W)*no-vig


# ---------------------------------------------------------------- box scores

def load_box(matchup_db, season):
    c = sqlite3.connect(f"file:{matchup_db}?{URI}", uri=True)
    q = ("SELECT p.gid, g.date, p.team, p.pid, p.pos, p.starter, p.min, p.fga, p.fta, p.fg3a, p.fg3m, p.reb, p.ast, "
         "p.pts, p.tov FROM player_games p JOIN games g ON g.gid = p.gid WHERE g.season = ?")
    rows = []
    for gid, d, tm, pid, pos, st, *v in c.execute(q, (season,)):
        r = {"gid": gid, "date": d, "team": tm, "pid": pid, "pos": pos, "starter": int(st or 0)}
        r.update({k: float(x or 0) for k, x in zip(COLS, v)})
        rows.append(add_combos(r))
    return rows


def prior_rows(gamelogs_db, season):
    """Last season's rows (nba_role.Priors wants min, fga, fta, fg3a, fg3m, reb, ast, pts)."""
    rows, _g = NR.load(gamelogs_db)
    return rows.get(season, [])


def groups_of(rows):
    return {r["pid"]: NR.group(r["pos"]) for r in rows if r["pos"]}


class Hist:
    """Per team, its games in date order; per player, his appearances. Only games before a date are ever read."""

    def __init__(self, rows):
        self.season = NR.Season([r for r in rows if r["min"] > 0])
        self.team_games = defaultdict(list)                  # team -> [(date, gid)]
        self.box = {}                                        # (gid, team) -> {pid: row}
        seen = set()
        for r in rows:
            k = (r["gid"], r["team"])
            self.box.setdefault(k, {})[r["pid"]] = r
            if k not in seen:
                seen.add(k)
                self.team_games[r["team"]].append((r["date"], r["gid"]))
        for v in self.team_games.values():
            v.sort()

    def before(self, team, date):
        return [(d, g, self.box[(g, team)]) for d, g in self.team_games.get(team, ()) if d < date]

    def rotation(self, team, date):
        """Rotation players: >= ROT_MIN average over >= ROT_GAMES games for the team this season."""
        m = defaultdict(list)
        for _d, _g, b in self.before(team, date):
            for p, r in b.items():
                if r["min"] > 0:
                    m[p].append(r["min"])
        return {p for p, v in m.items() if len(v) >= ROT_GAMES and sum(v) / len(v) >= ROT_MIN}

    def streak_out(self, team, date, pid):
        """Consecutive team games before `date` he did not play, counting back from the last."""
        n = 0
        for _d, _g, b in reversed(self.before(team, date)):
            if pid in b and b[pid]["min"] > 0:
                break
            n += 1
        return n

    def return_game(self, team, date, pid):
        """(j, missed): tonight is his j-th game back after missing `missed` >= RET_MISSED straight team games,
        j <= MAX_J; else None. j = 1 means his last team game was the last one he missed."""
        prior = self.before(team, date)
        played = [pid in b and b[pid]["min"] > 0 for _d, _g, b in prior]
        if not any(played):
            return None
        j = 1
        i = len(played) - 1
        while i >= 0 and played[i]:
            j += 1
            i -= 1
        if j > MAX_J:
            return None
        miss = 0
        while i >= 0 and not played[i]:
            miss += 1
            i -= 1
        if miss < RET_MISSED or i < 0:                   # i < 0: never played before the gap (a debut)
            return None
        return j, miss

    def start_streak(self, team, date, pid, starting):
        """With tonight's role known (`starting`), (kind, j): kind 'new_starter' if tonight is his j-th straight
        start after a game he played off the bench; 'to_bench' if his j-th straight bench game after >= 3 starts."""
        apps = [b[pid] for _d, _g, b in self.before(team, date) if pid in b and b[pid]["min"] > 0]
        if not apps:
            return None
        flags = [r["starter"] for r in apps] + [1 if starting else 0]
        j = 0
        for f in reversed(flags):
            if f != flags[-1]:
                break
            j += 1
        if j > MAX_J or j == len(flags):
            return None
        rest = flags[:-j]
        if starting:
            return ("new_starter", j) if rest and rest[-1] == 0 else None
        k = 0
        for f in reversed(rest):
            if not f:
                break
            k += 1
        return ("to_bench", j) if k >= 3 else None


def min_bucket(m):
    return "<15" if m < 15 else "15-25" if m < 25 else "25+"


def miss_bucket(n):
    return "2-4" if n <= 4 else "5-9" if n <= 9 else "10+"


def project(h, priors, groups, team, date, active, absent):
    return NR.project(h.season, priors, groups, team, date, set(active), set(absent), mode="v3")


def apply_minutes(v, new_min):
    """Scale one player's projection to new minutes (volume per minute unchanged)."""
    f = new_min / v["min"] if v["min"] > 0 else 0.0
    out = dict(v)
    for k in ("min", "fga", "fta", "fg3a", "reb", "ast", "pts", "fg3m"):
        out[k] = v[k] * f
    return out


# ---------------------------------------------------------------- the 2025-26 fit

def fit(matchup_db, gamelogs_db, season="2025-26"):
    """Mean minutes residual (actual - v3 projection) for the role events, by bucket, on `season`. The v3 model is
    given the players who actually played (hindsight active list) and the rotation players who did not."""
    rows = load_box(matchup_db, season)
    groups = groups_of(rows)
    for r in prior_rows(gamelogs_db, NR.PREV[season]):
        groups.setdefault(r["pid"], None)
    pri_groups = dict(groups)
    priors = NR.Priors(prior_rows(gamelogs_db, NR.PREV[season]), pri_groups)
    h = Hist(rows)
    acc = defaultdict(list)
    for team, games in h.team_games.items():
        for date, gid in games:
            b = h.box[(gid, team)]
            played = {p for p, r in b.items() if r["min"] > 0}
            if len(h.before(team, date)) < 5:
                continue
            absent = h.rotation(team, date) - played
            pr = project(h, priors, groups, team, date, played, absent)
            for p in played:
                if p not in pr:
                    continue
                res = b[p]["min"] - pr[p]["min"]
                base = pr[p]["base_min"]
                rg = h.return_game(team, date, p)
                if rg:
                    acc[f"return j{rg[0]} missed {miss_bucket(rg[1])}"].append(res)
                ss = h.start_streak(team, date, p, b[p]["starter"])
                if ss:
                    acc[f"{ss[0]} j{ss[1]} base {min_bucket(base)}"].append(res)
                tb = [rx[0] for x in played - {p} if (rx := h.return_game(team, date, x)) and rx[0] <= MAX_J]
                if tb and not rg:
                    acc[f"tmback j{min(tb)} base {min_bucket(base)}"].append(res)
                acc["all"].append(res)
    return {k: {"n": len(v), "resid": round(sum(v) / len(v), 2)} for k, v in sorted(acc.items())}


def adjustment(fitd, key, min_n=30):
    e = fitd.get(key)
    return e["resid"] if e and e["n"] >= min_n else 0.0


# ---------------------------------------------------------------- news

TEAM_NICK = {
    "hawks": "ATL", "celtics": "BOS", "nets": "BKN", "hornets": "CHA", "bulls": "CHI", "cavaliers": "CLE", "cavs": "CLE",
    "mavericks": "DAL", "mavs": "DAL", "nuggets": "DEN", "pistons": "DET", "warriors": "GSW", "rockets": "HOU",
    "pacers": "IND", "clippers": "LAC", "lakers": "LAL", "grizzlies": "MEM", "heat": "MIA", "bucks": "MIL",
    "timberwolves": "MIN", "wolves": "MIN", "pelicans": "NOP", "knicks": "NYK", "thunder": "OKC", "magic": "ORL",
    "76ers": "PHI", "sixers": "PHI", "suns": "PHX", "trail blazers": "POR", "blazers": "POR", "kings": "SAC",
    "spurs": "SAS", "raptors": "TOR", "jazz": "UTA", "wizards": "WAS"}
LINEUP_RE = re.compile(r"(?:lineup alert: )?(?:the )?([a-z0-9 ]+?) (?:will start|list starters as) (.+?) on "
                       r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", re.I)
LIMIT_RE = re.compile(r"minutes? (?:restriction|limit)|limited minutes|minutes monitored|limited to (?:around |about )?"
                      r"\d+ minutes", re.I)
NO_LIMIT_RE = re.compile(r"(?:won'?t|won’t|will not|no longer|no|without|not) (?:have |be on |be |on )?(?:a |any )?"
                         r"minutes? (?:restriction|limit)", re.I)
RANGE_RE = re.compile(r"(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2}) minutes?|(?:limited to|around|about) (\d{1,2}) minutes", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s).split()


def name_index(rows):
    """team -> list of (pid, first, last tokens) from this season's box (names come from the lines db)."""
    return rows


class Names:
    """Player names -> pids per team, from the lines db's player column (FanDuel/DraftKings spellings)."""

    def __init__(self, lines_db, team_of, pairs=None):
        if pairs is None:
            c = sqlite3.connect(f"file:{lines_db}?{URI}", uri=True)
            pairs = c.execute("SELECT pid, player FROM quotes GROUP BY pid, player").fetchall()
        self.full = {}
        self.by_team = defaultdict(list)
        for pid, name in pairs:
            if pid is None:
                continue
            t = norm(name)
            if not t:
                continue
            self.full[" ".join(t)] = pid
            for tm in team_of.get(pid, ()):
                self.by_team[tm].append((pid, t, bool(re.search(r"\bjr\b", name, re.I))))

    def in_team(self, team, token):
        """A starter token from a lineup alert ('Williams', 'Jalen Williams', 'Gilgeous-Alexander') -> pid or None."""
        t = norm(token)
        if not t:
            return None
        cands = self.by_team.get(team, ())
        if re.search(r"\bjr\b", token, re.I):
            cands = [c for c in cands if c[2]] or cands
        for rule in (lambda nm: nm[-len(t):] == t, lambda nm: len(t) == 1 and t[0] in nm[1:],
                     lambda nm: len(t) == 1 and nm[0] == t[0]):
            hits = list(dict.fromkeys(p for p, nm, _jr in cands if rule(nm)))
            if len(hits) == 1:
                return hits[0]
            if hits:
                return None
        return None

    def find(self, text):
        """Full player names in free text -> pids (longest first)."""
        t = " ".join(norm(text))
        out = []
        for nm, pid in self.full.items():
            if len(nm.split()) >= 2 and re.search(rf"\b{re.escape(nm)}\b", t):
                out.append(pid)
        return out


WEEKDAY = {d: i for i, d in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))}


def game_date_for(posted_utc, weekday):
    """The game date a post's weekday names: the first date >= the post's US/Eastern date with that weekday."""
    t = dt.datetime.fromisoformat(posted_utc.replace("Z", "+00:00")) - dt.timedelta(hours=5)
    d = t.date()
    for k in range(7):
        x = d + dt.timedelta(days=k)
        if x.weekday() == WEEKDAY[weekday.lower()]:
            return x.isoformat()
    return None


def parse_underdog(path, names, team_dates):
    """Underdog posts -> events: ('lineup', team, date, t, {pids}) and ('limit', pid, date, t, minutes or None)
    and ('nolimit', pid, date, t, None). `team_dates`: team -> set of game dates (to place a post with no weekday)."""
    seen, ev, unparsed = set(), [], 0
    for line in open(path):
        j = json.loads(line)
        if j["id"] in seen:
            continue
        seen.add(j["id"])
        text, t = j["text"].replace("\n", " "), j["t"][:19]
        m = LINEUP_RE.search(text)
        if m and m.group(1).lower().strip() in TEAM_NICK:
            team = TEAM_NICK[m.group(1).lower().strip()]
            d = game_date_for(j["t"], m.group(3))
            toks = [x.strip() for x in re.split(r",|\band\b", m.group(2)) if x.strip()]
            got = [names.in_team(team, x) for x in toks]
            pids = {p for p in got if p}
            if len(toks) == 5 and len(pids) >= 4 and len(pids) == sum(1 for p in got if p):
                ev.append(("lineup", team, d, t, pids))       # a starter with no props may stay unresolved
            else:
                unparsed += 1
            continue
        if NO_LIMIT_RE.search(text) or LIMIT_RE.search(text):
            pids = names.find(text)
            wd = re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", text, re.I)
            if len(pids) != 1:
                unparsed += 1
                continue
            d = game_date_for(j["t"], wd.group(1)) if wd else None
            if d is None:                                    # "tonight": the next game date of his team (by box)
                d = (dt.datetime.fromisoformat(j["t"].replace("Z", "+00:00")) - dt.timedelta(hours=5)).date().isoformat()
            if NO_LIMIT_RE.search(text):
                ev.append(("nolimit", pids[0], d, t, None))
            else:
                r = RANGE_RE.search(text)
                mins = None
                if r:
                    mins = (int(r.group(1)) + int(r.group(2))) / 2 if r.group(1) else float(r.group(3))
                ev.append(("limit", pids[0], d, t, mins))
    return ev, unparsed


# ---------------------------------------------------------------- injury reports

class Reports:
    """Official report states per (game_date, team): [(published_at, {pid: status})], and Underdog 'out' items."""

    def __init__(self, news_db, since="0000"):
        c = sqlite3.connect(f"file:{news_db}?{URI}", uri=True, timeout=30)
        marks = defaultdict(lambda: defaultdict(dict))
        for mark, pub, gd, tm, pid, st in c.execute(
                "SELECT mark, published_at, game_date, team, pid, status FROM snapshots WHERE pid IS NOT NULL "
                "AND game_date >= ?", (since,)):
            marks[(gd, tm)][(pub[:19], mark)][pid] = st
        self.states = {k: sorted((pm[0], st) for pm, st in v.items()) for k, v in marks.items()}
        self.ud_out = defaultdict(list)                      # (game_date, pid) -> [detected_at]
        for t, pid, gd in c.execute("SELECT detected_at, pid, game_date FROM news_items WHERE source = 'x' AND "
                                    "status IN ('out', 'doubtful') AND pid IS NOT NULL AND seeded = 0 AND game_date >= ?",
                                    (since,)):
            self.ud_out[(gd, pid)].append(t[:19])

    def at(self, date, team, t):
        v = self.states.get((date, team), [])
        i = bisect.bisect_right([x[0] for x in v], t) - 1
        return v[i][1] if i >= 0 else {}

    def times(self, date, team):
        return [x[0] for x in self.states.get((date, team), [])]

    def out_at(self, date, team, t):
        st = self.at(date, team, t)
        return {p for p, s in st.items() if s in ("Out", "Doubtful")}

    def ud_out_at(self, date, pid, t):
        return any(x <= t for x in self.ud_out.get((date, pid), ()))


# ---------------------------------------------------------------- lines

def no_vig(o, u):
    a, b = 1 / o, 1 / u
    return a / (a + b)


class Lines:
    def __init__(self, lines_db):
        self.c = sqlite3.connect(f"file:{lines_db}?{URI}", uri=True)

    def game(self, gid, pids):
        """{(pid, market, book): [(seen_at, {(line, side): odds})]} states after each change."""
        q = ("SELECT seen_at, book, pid, stat, line, side, odds FROM quotes WHERE gid = ? AND stat IN "
             f"({','.join(repr(m) for m in MARKETS)}) ORDER BY seen_at")
        cur = defaultdict(dict)
        hist = defaultdict(list)
        for t, book, pid, stat, line, side, odds in self.c.execute(q, (gid,)):
            if pid not in pids:
                continue
            k = (pid, stat, book)
            st = cur[k]
            if odds is None:
                st.pop((round(line, 1), side), None)
            else:
                st[(round(line, 1), side)] = odds
            h = hist[k]
            if h and h[-1][0] == t[:19]:
                h[-1] = (t[:19], dict(st))
            else:
                h.append((t[:19], dict(st)))
        return hist

    def tip(self, gid):
        r = self.c.execute("SELECT tip_utc FROM quotes WHERE gid = ? LIMIT 1", (gid,)).fetchone()
        return r[0].replace("Z", "")[:19] if r else None


def main_rung(st):
    two = [ln for (ln, s) in st if s == "over" and (ln, "under") in st]
    if not two:
        return None
    ln = min(two, key=lambda x: (abs(no_vig(st[(x, "over")], st[(x, "under")]) - 0.5), x))
    return ln, st[(ln, "over")], st[(ln, "under")]


def state_at(h, t):
    i = bisect.bisect_right([x[0] for x in h], t) - 1
    return h[i][1] if i >= 0 else {}


def first_rung_from(h, t, tip):
    """The main rung as it stood at t, or the first two-sided one after t (before tip): (time, line, over, under)."""
    r = main_rung(state_at(h, t))
    if r:
        return (t, *r)
    for ts, st in h:
        if ts > t and ts < tip:
            r = main_rung(st)
            if r:
                return (ts, *r)
    return None


def p_side(mu, market, line, side):
    if market in COMBO_R:
        NR.NB_R.setdefault(market, COMBO_R[market])
    return NR.p_side(mu, market, line, side)


def plus(t, minutes):
    return (dt.datetime.fromisoformat(t) + dt.timedelta(minutes=minutes)).isoformat()[:19]



# ---------------------------------------------------------------- the test

class GameLines:
    def __init__(self, hist):
        self.h = {k: ([x[0] for x in v], [x[1] for x in v]) for k, v in hist.items()}

    def rung(self, key, t, tip):
        """(time, line, over, under): the main rung at t, else the first two-sided one after t and before tip."""
        if key not in self.h:
            return None
        ts, sts = self.h[key]
        i = bisect.bisect_right(ts, t) - 1
        if i >= 0:
            r = main_rung(sts[i])
            if r:
                return (t, *r)
        for j in range(max(i + 1, 0), len(ts)):
            if ts[j] >= tip:
                break
            r = main_rung(sts[j])
            if r:
                return (ts[j], *r)
        return None

    def openers(self, tip):
        out = set()
        for ts, sts in self.h.values():
            for t, st in zip(ts, sts):
                if t < tip and main_rung(st):
                    out.add(t)
                    break
        return out


def last_mean(h, team, date, pid, col, n=10):
    xs = [b[pid][col] for _d, _g, b in h.before(team, date) if pid in b and b[pid]["min"] > 0][-n:]
    return sum(xs) / len(xs) if xs else None


def usage(used, mins, team_used):
    return 20.0 * (used / mins) / (team_used / 240.0) if mins > 0 and team_used > 0 else None


def grade(actual, line, side, price):
    if actual == line:
        return 0.0, None
    win = actual > line if side == "over" else actual < line
    return (price - 1.0 if win else -1.0), win


def beat_close(side, line, over, under, c):
    """+1 beat, 0 tie, -1 not; c = the close's (line, over, under)."""
    cl, co, cu = c
    if cl != line:
        up = cl > line
        return 1 if (up if side == "over" else not up) else -1
    p0, p1 = no_vig(over, under), no_vig(co, cu)
    if abs(p1 - p0) < 1e-9:
        return 0
    return 1 if ((p1 > p0) if side == "over" else (p1 < p0)) else -1


def team_news(h, reps, lineups, limits, team, date, t, recent, rot, prev_rep):
    """What is known about a team at time t: (signature, active, absent, back, starters, limits)."""
    rep = reps.at(date, team, t)
    out = {p for p, s in rep.items() if s in ("Out", "Doubtful")}
    out |= {p for p in recent | rot if reps.ud_out_at(date, p, t)}
    back = {}
    for x in rot:
        rg = h.return_game(team, date, x)
        if not rg or x in out:
            continue
        if rg[0] == 1 and not (x in rep or prev_rep.get(x) in ("Out", "Doubtful")):
            continue                                   # not seen injured on this team: a trade, not a return
        if rg[0] == 1 and not rep:
            continue                                   # no report for tonight yet
        back[x] = rg
    lu = [x for x in lineups.get((team, date), ()) if x[0] <= t]
    starters = lu[-1][1] if lu else None
    lim = {}
    for p in recent | rot:
        v = [x for x in limits.get((p, date), ()) if x[0] <= t]
        if v and v[-1][1] == "limit":
            lim[p] = v[-1][2]
    sig = (frozenset(out), tuple(sorted(back)), frozenset(starters or ()), tuple(sorted(lim.items())))
    return sig, (recent - out) | set(back), rot & out, back, starters, lim


MINX = None        # (rolex_minx.Minx, rolex_minx.Ctx, {(date, team): (opp, home)}): MINX minutes (ROLEX_MINX)


def project_spots(h, priors, groups, fitd, team, date, active, absent, back, starters, lim):
    """v3 projection with the role corrections: {pid: (projection, [own spots])}."""
    pr = project(h, priors, groups, team, date, active, absent)
    mx = None
    if MINX is not None:
        import rolex_minx as MX
        M, cx, opp_of = MINX
        opp, home = opp_of[(date, team)]
        st = set(starters) if starters is not None else MX.projected_starters(h, team, date, active)
        f, _v = MX.features(cx, priors, team, opp, home, date, active, absent, st)
        mx = {p: M.predict(x) for p, x in f.items()}
    adj = {}
    for p, v in pr.items():
        m, why = v["min"], []
        if starters is not None:
            ss = h.start_streak(team, date, p, p in starters)
            if ss:
                m += adjustment(fitd, f"{ss[0]} j{ss[1]} base {min_bucket(v['base_min'])}")
                why.append(ss)
        if p in back:
            j, miss = back[p]
            m += adjustment(fitd, f"return j{j} missed {miss_bucket(miss)}")
            why.append(("self_back", j))
        if V2:                                     # run1 review: boosts ~65% real, cuts ~0%
            dm = m - v["base_min"]
            benched = any(w[0] == "to_bench" for w in why)
            m = v["base_min"] + (KEEP_UP * dm if dm > 0 else KEEP_UP * dm if benched else 0.0)
        if mx is not None and p in mx:
            m = mx[p]
        if p in lim:
            m = lim[p] if lim[p] else LIMIT_FACTOR * m
            why.append(("limit", 1))
        adj[p] = (add_combos(apply_minutes(v, max(m, 0.0))), why)
    return adj


def run_test(matchup_db, gamelogs_db, lines_db, news_db, ud_path, fit_path):
    fitd = json.load(open(fit_path))
    rows, prev = load_box(matchup_db, "2026-27"), load_box(matchup_db, "2025-26")
    groups = groups_of(prev)
    groups.update(groups_of(rows))
    priors = NR.Priors(prev, groups)
    h = Hist(rows)
    team_of = defaultdict(set)
    for r in rows:
        team_of[r["pid"]].add(r["team"])
    names = Names(lines_db, team_of)
    ud_ev, unparsed = parse_underdog(ud_path, names, None)
    lineups, limits = defaultdict(list), defaultdict(list)
    for e in ud_ev:
        if e[0] == "lineup":
            lineups[(e[1], e[2])].append((e[3], e[4]))
        else:
            limits[(e[1], e[2])].append((e[3], e[0], e[4]))
    for v in list(lineups.values()) + list(limits.values()):
        v.sort(key=lambda x: x[0])
    reps = Reports(news_db)
    L = Lines(lines_db)
    mc = sqlite3.connect(f"file:{matchup_db}?{URI}", uri=True)
    games = mc.execute("SELECT gid, date, home, away FROM games WHERE season = '2026-27' AND gid LIKE '002%' "
                       "ORDER BY date, gid").fetchall()
    if os.environ.get("ROLEX_MINX"):
        global MINX
        import rolex_minx as MX
        cx = MX.Ctx(rows, groups)
        cx.h = h
        cx.set_scores(mc.execute("SELECT gid, date, home, away, home_pts, away_pts FROM games WHERE season = '2026-27' "
                                 "AND gid LIKE '002%'").fetchall())
        opp_of = {}
        for _g, d_, hm, aw in games:
            opp_of[(d_, hm)], opp_of[(d_, aw)] = (aw, True), (hm, False)
        MINX = (MX.Minx(json.load(open(os.environ["ROLEX_MINX"]))), cx, opp_of)
    bets = {(cell, d): {} for cell in ("MODEL", "BLIND") for d in DELAYS}
    info = {"lineup_alerts": sum(1 for e in ud_ev if e[0] == "lineup"), "limit_posts": sum(1 for e in ud_ev if e[0] == "limit"),
            "nolimit_posts": sum(1 for e in ud_ev if e[0] == "nolimit"), "unparsed_posts": unparsed, "games": 0,
            "moments": 0, "spot_moments": 0}
    for gid, date, home, away in games:
        if (gid, home) not in h.box or (gid, away) not in h.box:
            continue
        tip = L.tip(gid)
        if not tip:
            continue
        gl = GameLines(L.game(gid, set(team_of)))
        if not gl.h:
            continue
        info["games"] += 1
        opens = gl.openers(tip)
        for team in (home, away):
            prior = h.before(team, date)
            if len(prior) < 5:
                continue
            recent = {p for _d, _g, b in prior[-10:] for p, r in b.items() if r["min"] > 0}
            rot = h.rotation(team, date)
            team_used = sum(sum(r["fga"] + 0.44 * r["fta"] for r in b.values()) for _d, _g, b in prior) / len(prior)
            prev_date = prior[-1][0]
            prev_rep = reps.at(prev_date, team, "9999")
            moments = set(reps.times(date, team)) | opens
            for p in recent | rot:
                moments |= {t for t in reps.ud_out.get((date, p), ())}
                moments |= {x[0] for x in limits.get((p, date), ())}
            moments |= {x[0] for x in lineups.get((team, date), ())}
            lo = plus(tip, -36 * 60)
            moments = sorted(t for t in moments if lo <= t < tip)
            last_sig = None
            for t in moments:
                info["moments"] += 1
                sig, active, absent, back, starters, lim = team_news(h, reps, lineups, limits, team, date, t,
                                                                     recent, rot, prev_rep)
                if sig != last_sig:
                    adj = project_spots(h, priors, groups, fitd, team, date, active, absent, back, starters, lim)
                    last_sig = sig
                team_spots = [("teammate_out", n, x) for x in absent if (n := h.streak_out(team, date, x) + 1) <= MAX_J]
                team_spots += [("teammate_back", rg[0], x) for x, rg in back.items()]
                for p, (v, why) in adj.items():
                    spots = [(k, j) for k, j, x in team_spots if x != p] + why
                    if not spots and not PLACEBO:
                        continue
                    if spots and PLACEBO:
                        continue
                    info["spot_moments"] += 1
                    used0 = sum(b[p]["fga"] + 0.44 * b[p]["fta"] for _d, _g, b in prior[-5:] if p in b)
                    min0 = sum(b[p]["min"] for _d, _g, b in prior[-5:] if p in b)
                    u0, u1 = usage(used0, min0, team_used), usage(v["fga"] + 0.44 * v["fta"], v["min"], team_used)
                    for market, col in MARKETS.items():
                        m10 = last_mean(h, team, date, p, col)
                        mu = v[col]
                        if not m10 or m10 <= 0:
                            continue
                        dirn = "over" if mu >= m10 * (1 + DIR_PCT) else "under" if mu <= m10 * (1 - DIR_PCT) else None
                        if not dirn:
                            continue
                        for d in DELAYS:
                            tb = plus(t, d)
                            cand = []
                            for book in ("fd", "dk"):
                                r = gl.rung((p, market, book), tb, tip)
                                if not r:
                                    continue
                                ts_, line, o, u = r
                                price = o if dirn == "over" else u
                                pm = p_side(mu, market, line, dirn)
                                if V2:
                                    nv = no_vig(o, u)
                                    pm = W * pm + (1 - W) * (nv if dirn == "over" else 1 - nv)
                                ev = pm * price - 1
                                cand.append((ev, book, ts_, line, o, u, price))
                            if not cand:
                                continue
                            rec = {"date": date, "gid": gid, "team": team, "pid": p, "market": market, "side": dirn,
                                   "news_at": t, "mu": round(mu, 2), "last10": round(m10, 2), "min": round(v["min"], 1),
                                   "base_min": round(v["base_min"], 1), "usg0": u0 and round(u0, 1),
                                   "usg1": u1 and round(u1, 1), "spots": sorted(set(spots))}
                            key = (gid, p, market, dirn)
                            best = max(cand)
                            if best[0] >= EV_MIN and key not in bets[("MODEL", d)]:
                                bets[("MODEL", d)][key] = dict(rec, ev=round(best[0], 4), book=best[1], bet_at=best[2],
                                                               line=best[3], over=best[4], under=best[5], price=best[6])
                            if key not in bets[("BLIND", d)]:
                                bl = min(cand, key=lambda c: ((c[3] if dirn == "over" else -c[3]), -c[6]))
                                bets[("BLIND", d)][key] = dict(rec, ev=round(bl[0], 4), book=bl[1], bet_at=bl[2],
                                                               line=bl[3], over=bl[4], under=bl[5], price=bl[6])
        # grade this game's bets now (its lines are loaded)
        for cell in bets.values():
            for key, b in cell.items():
                if b["gid"] != gid or "u" in b:
                    continue
                row = h.box[(gid, b["team"])].get(b["pid"])
                if not row or row["min"] <= 0:
                    b["u"] = None
                    continue
                actual = row[MARKETS[b["market"]]]
                b["actual"] = actual
                b["u"], b["win"] = grade(actual, b["line"], b["side"], b["price"])
                c = gl.rung((b["pid"], b["market"], b["book"]), tip, plus(tip, 1))
                ck = gl.h[(b["pid"], b["market"], b["book"])]
                i = bisect.bisect_right(ck[0], tip) - 1
                cr = main_rung(ck[1][i]) if i >= 0 else None
                if cr:
                    b["close"] = cr
                    b["beat"] = beat_close(b["side"], b["line"], b["over"], b["under"], cr)
                    cp = cr[1] if b["side"] == "over" else cr[2]
                    b["u_close"] = grade(actual, cr[0], b["side"], cp)[0]
    return bets, info


def boot(rows, f, reps=2000, seed=7):
    by = defaultdict(list)
    for r in rows:
        by[r["date"]].append(r)
    ds = list(by)
    rnd = random.Random(seed)
    vals = []
    for _ in range(reps):
        s = [r for _k in range(len(ds)) for r in by[ds[rnd.randrange(len(ds))]]]
        v = f(s)
        if v is not None:
            vals.append(v)
    vals.sort()
    return (vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1]) if vals else (None, None)


def roi(rs):
    return 100 * sum(r["u"] for r in rs) / len(rs) if rs else None


def beat_rate(rs):
    nt = [r for r in rs if r.get("beat") in (1, -1)]
    return 100 * sum(r["beat"] == 1 for r in nt) / len(nt) if nt else None


def summarize(rs, ci=True):
    g = [r for r in rs if r.get("u") is not None]
    if not g:
        return {"n": 0}
    dec = [r for r in g if r["win"] is not None]
    wc = [r for r in g if "u_close" in r]
    out = {"n": len(g), "win%": round(100 * sum(r["win"] for r in dec) / len(dec), 1) if dec else None,
           "roi%": round(roi(g), 2), "beat_close%": beat_rate(g) and round(beat_rate(g), 1),
           "ties": sum(r.get("beat") == 0 for r in g),
           "roi_at_close%": round(roi(wc), 2) if wc else None, "dates": len({r["date"] for r in g})}
    if ci:
        out["roi_ci90"] = [round(x, 1) for x in boot(g, roi)]
        out["beat_ci90"] = [x and round(x, 1) for x in boot(g, beat_rate)]
    return out


def verdict(s):
    if not s.get("n"):
        return "FAIL (no bets)"
    lo = s["beat_ci90"][0]
    if lo is not None and lo > 50 and s["roi%"] > 0 and s["roi%"] > (s["roi_at_close%"] or -1e9):
        return "PASS"
    if lo is not None and lo > 50:
        return "PROMISING"
    return "FAIL"


def report(bets, info, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    res = {"info": info, "cells": {}}
    for (cell, d), bs in bets.items():
        rs = list(bs.values())
        s = summarize(rs)
        s["verdict"] = verdict(s)
        res["cells"][f"{cell} +{d}m"] = s
        if d == 5:
            sp = {}
            split = {"spot": lambda r: sorted({k for k, _j in r["spots"]}),
                     "game_j": lambda r: [f"j{min((j for _k, j in r['spots']), default=0)}"],
                     "side": lambda r: [r["side"]], "book": lambda r: [r["book"]], "market": lambda r: [r["market"]]}
            for nm, f in split.items():
                grp = defaultdict(list)
                for r in rs:
                    for k in f(r):
                        grp[k].append(r)
                sp[nm] = {k: summarize(v, ci=False) for k, v in sorted(grp.items())}
            res["cells"][f"{cell} +{d}m"]["splits"] = sp
        with open(out / f"bets_{cell}_{d}m.jsonl", "w") as fh:
            for r in rs:
                fh.write(json.dumps(r, default=list) + "\n")
    json.dump(res, open(out / "result.json", "w"), indent=1, default=list)
    return res


if __name__ == "__main__":
    if sys.argv[1] == "fit":
        res = fit(sys.argv[2], sys.argv[3])
        json.dump(res, open(sys.argv[4], "w"), indent=1)
        for k, v in res.items():
            print(f"{k:40s} n={v['n']:6d}  resid {v['resid']:+.2f} min")
    elif sys.argv[1] in ("test", "placebo", "test2", "placebo2"):
        PLACEBO = sys.argv[1].startswith("placebo")
        V2 = sys.argv[1].endswith("2")
        W = float(os.environ.get("ROLEX_W", "1.0"))
        b, i = run_test(*sys.argv[2:8])
        r = report(b, i, sys.argv[8])
        print(json.dumps(r["info"]))
        for k, v in r["cells"].items():
            print(k, {x: y for x, y in v.items() if x != "splits"})
