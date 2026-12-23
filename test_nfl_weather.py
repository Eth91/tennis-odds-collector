import datetime as dt
import nfl_weather as NW


def test_update_indoor_outdoor_forecast_and_skip():
    sched = [
        {"gid": "g1", "season": 2026, "stadium": "Lambeau Field", "roof": "outdoors", "utc": "2026-12-01T18:00:00Z"},
        {"gid": "g2", "season": 2026, "stadium": "Ford Field", "roof": "dome", "utc": "2026-12-01T18:00:00Z"},
        {"gid": "g3", "season": 2026, "stadium": "Lucas Oil Stadium", "roof": None, "utc": "2026-12-01T18:00:00Z"},  # retractable, unlisted
        {"gid": "g4", "season": 2026, "stadium": "Soldier Field", "roof": "outdoors", "utc": "2026-12-23T01:00:00Z"},  # upcoming
        {"gid": "g5", "season": 2026, "stadium": "Nowhere", "roof": "outdoors", "utc": "2026-12-01T18:00:00Z"},
        {"gid": "g6", "season": 2026, "stadium": "Soldier Field", "roof": "outdoors", "utc": "2027-02-01T01:00:00Z"},  # too far ahead
    ]
    calls = []

    def get(base, q):
        calls.append(base)
        hrs = [(dt.datetime(2026, 11, 30) + dt.timedelta(hours=i)) for i in range(24 * 25)]
        return {"hourly": {"time": [h.strftime("%Y-%m-%dT%H:00") for h in hrs],
                           "wind_speed_10m": [10.0 if h.hour == 18 else 20.0 for h in hrs],
                           "wind_gusts_10m": [25.0] * len(hrs), "temperature_2m": [30.0] * len(hrs),
                           "precipitation": [0.1] * len(hrs)}}
    cache = {}
    now = dt.datetime(2026, 12, 22, 12)
    NW.update(sched, cache, now=now, get=get, pause=0)
    assert cache["g2"] == {"in": 1} and cache["g3"] == {"in": 1}
    assert cache["g1"]["w"] == round((10 + 20 + 20) / 3, 1) and cache["g1"]["g"] == 25 and cache["g1"]["t"] == 30
    assert "fc" not in cache["g1"] and cache["g4"]["fc"] == 1
    assert "g5" not in cache and "g6" not in cache
    assert any("archive" in c for c in calls) and any("forecast" in c for c in calls)
    n = len(calls)
    NW.update(sched, cache, now=now, get=get, pause=0)       # past games kept; only the forecast is fetched again
    assert len(calls) == n + 1 and "forecast" in calls[-1]
