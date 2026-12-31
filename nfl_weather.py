#!/usr/bin/env python3
"""NFL game weather for Pickz (the Windy / Not windy filters and tonight's weather on a player page).

nflverse's own wind column stops weeks behind and is blank for a third of outdoor games, so every game's weather
comes from Open-Meteo (free, no key) at the stadium for the 3 hours from kickoff: the archive for games older than
ARCHIVE_LAG days, the forecast API (which also serves the recent past) for the rest, up to FORECAST_DAYS ahead.
Indoor games (a dome, or a roof listed closed; a retractable roof with no listing counts as closed) carry no wind.

    python3 nfl_weather.py [CACHE.json]       # cron: refresh recent and upcoming games, fill any missing
Cache: {gid: {"w": mean wind mph, "g": top gust mph, "t": mean temp F, "p": rain/snow in, "in": 1 indoor,
              "fc": 1 a forecast (refreshed each run), "at": fetched UTC}}.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "nfl_weather.json"
SEASONS = (2025, 2026)
ARCHIVE_LAG = 7            # days: the archive's lag; newer games come from the forecast API (which keeps 92 past days)
FORECAST_DAYS = 14
WINDY = 12.0               # mph, mean over the 3 hours: the page's Windy line (model wind runs ~2 mph under stadium readings)
RETRACTABLE = {"State Farm Stadium", "Mercedes-Benz Stadium", "AT&T Stadium", "NRG Stadium", "Reliant Stadium",
               "Lucas Oil Stadium"}
STADIUMS = {               # (lat, lon)
    "State Farm Stadium": (33.528, -112.263), "Mercedes-Benz Stadium": (33.755, -84.401),
    "M&T Bank Stadium": (39.278, -76.623), "Highmark Stadium": (42.774, -78.787), "New Era Field": (42.774, -78.787),
    "Bank of America Stadium": (35.226, -80.853), "Soldier Field": (41.862, -87.617), "Paycor Stadium": (39.095, -84.516),
    "FirstEnergy Stadium": (41.506, -81.700), "Huntington Bank Field": (41.506, -81.700), "AT&T Stadium": (32.748, -97.093),
    "Empower Field at Mile High": (39.744, -105.020), "Ford Field": (42.340, -83.046), "Lambeau Field": (44.501, -88.062),
    "NRG Stadium": (29.685, -95.411), "Reliant Stadium": (29.685, -95.411), "Lucas Oil Stadium": (39.760, -86.164),
    "EverBank Stadium": (30.324, -81.637), "TIAA Bank Stadium": (30.324, -81.637),
    "GEHA Field at Arrowhead Stadium": (39.049, -94.484), "SoFi Stadium": (33.953, -118.339),
    "Allegiant Stadium": (36.091, -115.184), "Hard Rock Stadium": (25.958, -80.239), "U.S. Bank Stadium": (44.974, -93.258),
    "Gillette Stadium": (42.091, -71.264), "Caesars Superdome": (29.951, -90.081), "Mercedes-Benz Superdome": (29.951, -90.081),
    "MetLife Stadium": (40.814, -74.074), "Lincoln Financial Field": (39.901, -75.168), "Acrisure Stadium": (40.447, -80.016),
    "Lumen Field": (47.595, -122.332), "Levi's Stadium": (37.403, -121.970), "Raymond James Stadium": (27.976, -82.503),
    "Nissan Stadium": (36.166, -86.771), "FedExField": (38.908, -76.864), "Northwest Stadium": (38.908, -76.864),
    # games abroad
    "Bernabeu": (40.453, -3.688), "Maracana Stadium": (-22.912, -43.230), "FC Bayern Munich Stadium": (48.219, 11.625),
    "Tottenham Hotspur Stadium": (51.604, -0.066), "Wembley Stadium": (51.556, -0.280),
    "Melbourne Cricket Ground": (-37.820, 144.983), "Stade de France": (48.924, 2.360), "Estadio Banorte": (19.303, -99.150),
}
HOURLY = "wind_speed_10m,wind_gusts_10m,temperature_2m,precipitation"


def indoor(g):
    roof = (g.get("roof") or "").lower()
    if roof in ("dome", "closed"):
        return True
    return roof != "open" and g.get("stadium") in RETRACTABLE


def summarize(hours, kickoff):
    """{w, g, t, p} over the 3 hours from kickoff (naive UTC), from {iso hour: (wind, gust, temp, precip)}."""
    k = kickoff.replace(minute=0, second=0)
    rows = [hours[h] for h in ((k + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(3)) if h in hours]
    rows = [r for r in rows if r[0] is not None]
    if not rows:
        return None
    mean = lambda i: sum(r[i] for r in rows if r[i] is not None) / max(1, sum(1 for r in rows if r[i] is not None))
    return {"w": round(mean(0), 1), "g": round(max((r[1] or 0) for r in rows), 1), "t": round(mean(2)),
            "p": round(sum((r[3] or 0) for r in rows), 2)}


def fetch(lat, lon, start, end, archive, get=None):
    base = "https://archive-api.open-meteo.com/v1/archive" if archive else "https://api.open-meteo.com/v1/forecast"
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "hourly": HOURLY,
                                "wind_speed_unit": "mph", "temperature_unit": "fahrenheit",
                                "precipitation_unit": "inch", "timezone": "UTC"})
    if get is None:
        with urllib.request.urlopen(f"{base}?{q}", timeout=30) as r:
            j = json.loads(r.read())
    else:
        j = get(base, q)
    h = j.get("hourly") or {}
    return {t: (w, gu, te, p) for t, w, gu, te, p in zip(h.get("time", []), h.get("wind_speed_10m", []),
                                                           h.get("wind_gusts_10m", []), h.get("temperature_2m", []),
                                                           h.get("precipitation", []))}


def kick(g):
    return dt.datetime.fromisoformat(g["utc"].replace("Z", "")).replace(tzinfo=None) if g.get("utc") else None


def update(sched, cache, now=None, get=None, pause=0.3):
    """Fill `cache` in place: indoor games marked, outdoor games' weather fetched where missing, a forecast, or recent."""
    now = (now or dt.datetime.now(dt.timezone.utc)).replace(tzinfo=None)
    todo = defaultdict(list)                                  # (stadium, archive?) -> games
    for g in sched:
        if g["season"] not in SEASONS or not g.get("stadium") or not kick(g):
            continue
        k = kick(g)
        if k > now + dt.timedelta(days=FORECAST_DAYS):
            continue
        if indoor(g):
            cache[g["gid"]] = {"in": 1}
            continue
        if g["stadium"] not in STADIUMS:
            continue
        have = cache.get(g["gid"])
        recent = k > now - dt.timedelta(days=ARCHIVE_LAG)
        if have and not have.get("in") and not have.get("fc") and (
                not recent or have.get("at", "") > (k + dt.timedelta(hours=4)).isoformat()):
            continue                                          # fetched after the game: a past game's weather is fixed
        todo[(g["stadium"], not recent)].append(g)
    n = 0
    for (stadium, archive), games in todo.items():
        lat, lon = STADIUMS[stadium]
        start = min(kick(g) for g in games).date().isoformat()
        end = (max(kick(g) for g in games) + dt.timedelta(hours=4)).date().isoformat()
        try:
            hours = fetch(lat, lon, start, end, archive, get)
        except Exception as e:                                # noqa: BLE001
            print(f"{stadium}: {type(e).__name__} {e}", file=sys.stderr)
            continue
        for g in games:
            s = summarize(hours, kick(g))
            if s:
                s["at"] = now.replace(microsecond=0).isoformat()
                if kick(g) > now:
                    s["fc"] = 1
                cache[g["gid"]] = s
                n += 1
        if pause:
            time.sleep(pause)
    return n


def load(path=CACHE):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def main():
    import nfl_common as C
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else CACHE
    cache = load(path)
    n = update(C.schedule(None), cache)
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(json.dumps(cache, separators=(",", ":"), sort_keys=True))
    os.replace(tmp, path)
    print(f"{dt.datetime.now(dt.timezone.utc):%FT%TZ} weather: {n} games fetched, {len(cache)} cached")


if __name__ == "__main__":
    main()
