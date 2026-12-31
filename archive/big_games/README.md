# Big Games tab (archived 2026-12-28)

The bottom-bar tab listing players whose last game was unusually big. Taken out of Pickz at the user's request; nothing
here runs. The research behind it is still in `audit/big_game`.

- `big_games.py`: the list's calculation, from `nba_research.py`
- `big_games_tab.js`, `big_games_tab.css`: the tab, from `nba_research_ui.py`
- `test_big_games.py`: its tests (`python3 -m pytest archive/big_games`)

The last commit with it in the app is `a881922986`. To bring it back, put the pieces back where their first lines say, add
`["big", "Big Games"]` to `VIEWS` and `"big"` to the views `readHash` accepts, call `if (ST.view === "big") { bigRender(lst); return; }`
in `renderRows`, put `"big": big` in the payload, and in `build` (with `VS_CLOSE = HERE / "nba_vs_close.json"`):

```python
    # players whose last game was unusually big (the Big Games view); on any failure it is empty and the page builds
    try:
        vs = Path(vs_close) if vs_close else VS_CLOSE if lines is None else Path(lines).with_name("vs_close.json")
        big = big_games(mcon, games, cand, live, idx, official, both, trk, json.loads(vs.read_text()) if vs.exists() else {})
    except Exception as e:                                                   # noqa: BLE001
        big = []
        print(f"nba_research: big games unavailable ({type(e).__name__}: {e})")
```
