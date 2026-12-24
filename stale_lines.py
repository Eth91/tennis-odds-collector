"""Stale lines: one book has moved a prop's main line and the other, checked since, still hangs the old one.

A flag needs all of:
  agreed   both books hung the same main line just before the move (a gap that was already there is the Movers
           tab's FD/DK gap, not news)
  moved    the leading book's main line changed (a price-only change is not a move) and still stands
  lagging  the other book's main line is still the old one, AND that book had a successful scrape at least
           LAG_CHECK_MIN after the move. quotes is a change log, so "no change" alone proves nothing: a book whose
           scraper is down or behind looks unchanged too. Its last good scrape is read from the cycles table.
  fresh    the leading book also had a good scrape in the last FRESH_MIN (a dead feed's last line is not a move)
  pre-game the game has not started; the move is no older than MAX_AGE_H

This is a description of the two boards, not a pick and not a claim of value. Each flag is appended once to a log
(stale_flags_<sport>.jsonl) when it first fires, so it can be graded later against the close and the result.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

LAG_CHECK_MIN = 2
FRESH_MIN = 30
MAX_AGE_H = 6
BOOKS = ("fd", "dk")
OK = ("ok", "partial")
HERE = Path(__file__).resolve().parent


def _t(s):
    s = str(s)[:19]
    return dt.datetime.fromisoformat(s)


def last_ok(q):
    """{book: naive-UTC datetime of its last good scrape} from the lines DB's cycles table."""
    out = {}
    if q is None:
        return out
    try:
        rows = q.execute(f"SELECT book, MAX(ts) FROM cycles WHERE status IN ({','.join('?' * len(OK))}) GROUP BY book",
                         OK).fetchall()
    except Exception:                                               # noqa: BLE001  (no cycles table: no flags)
        return out
    for b, ts in rows:
        if ts:
            out[b] = _t(ts)
    return out


def _at(pts, t):
    """The point in force just before time t (the last one strictly earlier), or None."""
    prev = None
    for p in pts:
        if _t(p[0]) >= t:
            break
        prev = p
    return prev


def flags(full, ok, tips, now):
    """full = {(gid, pid, stat): {book: [[seen_at, line|None, over, under], ...]}} each book's main rung every time
    it changed, None once the prop came off (nba_research.line_history(full=...)); ok = last_ok(q); tips = {gid:
    tip ISO}; now aware or naive UTC. -> [flag dict], the newest move first."""
    nowu = now.astimezone(dt.timezone.utc).replace(tzinfo=None) if now.tzinfo else now
    out = []
    for (gid, pid, stat), bk in full.items():
        tip = tips.get(gid)
        if not tip or _t(tip) <= nowu:
            continue
        for lead in BOOKS:
            lag = [b for b in BOOKS if b != lead][0]
            lp, gp = bk.get(lead) or [], bk.get(lag) or []
            if len(lp) < 2 or not gp or lead not in ok or lag not in ok:
                continue
            cur = lp[-1]
            if cur[1] is None:
                continue
            i = len(lp) - 1                                        # the change that put up the current line
            while i > 0 and lp[i - 1][1] == cur[1]:
                i -= 1
            if i == 0 or lp[i - 1][1] is None:
                continue                                           # never moved, or it came back after a pull
            frm, to = lp[i - 1], lp[i]
            mt = _t(to[0])
            if nowu - mt > dt.timedelta(hours=MAX_AGE_H) or nowu - ok[lead] > dt.timedelta(minutes=FRESH_MIN):
                continue
            before, gnow = _at(gp, mt), gp[-1]
            if before is None or before[1] != frm[1] or gnow[1] != frm[1]:
                continue                                           # did not agree before, or the lagger moved too
            if ok[lag] - mt < dt.timedelta(minutes=LAG_CHECK_MIN):
                continue                                           # not checked since: can't tell lag from delay
            out.append({"id": f"{gid}|{pid}|{stat}", "gid": gid, "pid": pid, "market": stat,
                        "lead": lead, "lag": lag, "t": to[0][:19], "from": frm[1:], "to": cur[1:],
                        "lag_now": gnow[1:], "lag_since": gnow[0][:19],
                        "lead_ok": ok[lead].isoformat(), "lag_ok": ok[lag].isoformat(), "tip": str(tip)[:19],
                        "dir": "up" if cur[1] > frm[1] else "down"})
    out.sort(key=lambda f: f["t"], reverse=True)
    return out


def log(found, sport, now, path=None, tail=4000):
    """Appends each flag the first time it fires (key: prop + leading book + move time). Returns how many were new."""
    path = Path(path or HERE / f"stale_flags_{sport}.jsonl")
    seen = set()
    try:
        for ln in path.read_text().splitlines()[-tail:]:
            try:
                r = json.loads(ln)
                seen.add((r["id"], r["lead"], r["t"]))
            except (ValueError, KeyError):
                continue
    except OSError:
        pass
    stamp = now.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()
    new = [dict(f, fired_at=stamp, sport=sport) for f in found if (f["id"], f["lead"], f["t"]) not in seen]
    if new:
        with path.open("a") as fh:
            for r in new:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    return len(new)


def board(q, full, games, now, sport, write_log=True):
    """The payload's "stale" list for a slate (games: dicts with gid and utc), logged as it fires. Never raises: a
    failure here costs the tab, not the page."""
    try:
        found = flags(full, last_ok(q), {g["gid"]: g.get("utc") for g in games}, now)
        if write_log:
            log(found, sport, now)
        return found
    except Exception:                                               # noqa: BLE001
        return []
