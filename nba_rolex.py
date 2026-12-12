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
MAX_J = 3                                        # games 1-3 of a change
RET_MISSED = 2                                   # a return: >= 2 straight team games missed
LIMIT_FACTOR = 0.75                              # a stated minutes limit with no number: 75% of base (assumed)
MARKETS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
DIR_PCT = 0.08                                   # role direction: projection >= 8% above / below his last 10
EV_MIN = 0.05
DELAYS = (5, 0, 15)                              # minutes from the news to the bet; 5 is primary


# ---------------------------------------------------------------- box scores

def load_box(matchup_db, season):
    c = sqlite3.connect(f"file:{matchup_db}?immutable=1", uri=True)
    q = ("SELECT p.gid, g.date, p.team, p.pid, p.pos, p.starter, p.min, p.fga, p.fta, p.fg3a, p.fg3m, p.reb, p.ast, "
         "p.pts, p.tov FROM player_games p JOIN games g ON g.gid = p.gid WHERE g.season = ?")
    rows = []
    for gid, d, tm, pid, pos, st, *v in c.execute(q, (season,)):
        r = {"gid": gid, "date": d, "team": tm, "pid": pid, "pos": pos, "starter": int(st or 0)}
        r.update({k: float(x or 0) for k, x in zip(COLS, v)})
        rows.append(r)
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

    def __init__(self, lines_db, team_of):
        c = sqlite3.connect(f"file:{lines_db}?immutable=1", uri=True)
        self.full = {}
        self.by_team = defaultdict(list)
        for pid, name in c.execute("SELECT DISTINCT pid, player FROM board"):
            if pid is None:
                continue
            t = norm(name)
            if not t:
                continue
            self.full[" ".join(t)] = pid
            for tm in team_of.get(pid, ()):
                self.by_team[tm].append((pid, t))

    def in_team(self, team, token):
        """A starter token from a lineup alert ('Williams', 'Jalen Williams', 'Gilgeous-Alexander') -> pid or None."""
        t = norm(token)
        if not t:
            return None
        hits = [p for p, nm in self.by_team.get(team, ()) if nm[-len(t):] == t or (len(t) == 1 and t[0] in nm[1:])]
        hits = list(dict.fromkeys(hits))
        return hits[0] if len(hits) == 1 else None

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
            pids = {names.in_team(team, x) for x in toks}
            if len(toks) == 5 and None not in pids and len(pids) == 5:
                ev.append(("lineup", team, d, t, pids))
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

    def __init__(self, news_db):
        c = sqlite3.connect(f"file:{news_db}?immutable=1", uri=True)
        marks = defaultdict(lambda: defaultdict(dict))
        for mark, pub, gd, tm, pid, st in c.execute(
                "SELECT mark, published_at, game_date, team, pid, status FROM snapshots WHERE pid IS NOT NULL"):
            marks[(gd, tm)][(pub[:19], mark)][pid] = st
        self.states = {k: sorted((pm[0], st) for pm, st in v.items()) for k, v in marks.items()}
        self.ud_out = defaultdict(list)                      # (game_date, pid) -> [detected_at]
        for t, pid, gd in c.execute("SELECT detected_at, pid, game_date FROM news_items WHERE source = 'x' AND "
                                    "status IN ('out', 'doubtful') AND pid IS NOT NULL AND seeded = 0"):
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
        self.c = sqlite3.connect(f"file:{lines_db}?immutable=1", uri=True)

    def game(self, gid, pids):
        """{(pid, market, book): [(seen_at, {(line, side): odds})]} states after each change."""
        q = ("SELECT seen_at, book, pid, stat, line, side, odds FROM quotes WHERE gid = ? AND stat IN "
             "('points','rebounds','assists','threes') ORDER BY seen_at")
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
    return NR.p_side(mu, market, line, side)


def plus(t, minutes):
    return (dt.datetime.fromisoformat(t) + dt.timedelta(minutes=minutes)).isoformat()[:19]


if __name__ == "__main__" and sys.argv[1:2] == ["fit"]:
    res = fit(sys.argv[2], sys.argv[3])
    json.dump(res, open(sys.argv[4], "w"), indent=1)
    for k, v in res.items():
        print(f"{k:40s} n={v['n']:6d}  resid {v['resid']:+.2f} min")
