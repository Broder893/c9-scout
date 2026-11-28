# C9 Scout: VALORANT opponent scouting (Sky's The Limit 2026)

A local web app that builds a pre-match scouting dossier for Cloud9's VALORANT and Game Changers coaches:
map pool, lineup, defensive setups, attack patterns and Operator habits of any opponent.
Every number shows the rounds it comes from.

## Run it

1. Clone the GRID data **next to** this repo (never inside it), or set `STL_DATA_DIR` to its path:
   `git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter ../stl-hackathon-2026-grid-starter`
2. `pip install -r requirements.txt` (Python 3.11+)
3. `python run.py`

The first run extracts the 857 VALORANT series (~15-20 min) and builds a DuckDB database in `derived/`;
later runs start in a couple of seconds. The app opens at http://127.0.0.1:8000.
The built web app is committed in `web/dist`, so Node is only needed to change the interface
(`cd web && npm install && npm run dev`, with `python run.py` running for the API).

## Project layout

| Path | What it is |
|---|---|
| `pipeline/extract.py` | GRID feeds → `derived/*.parquet` (rounds, loadouts, casts, kills, plants) |
| `pipeline/build_db.py` | Parquet + meta + zones → `derived/c9scout.duckdb` (open it in DataGrip). Re-run after editing zones: `python run.py --rebuild-db` |
| `pipeline/auto_zones.py` | Callout zones for a map from Riot's callout points (`zones/callouts/`) |
| `pipeline/zone_editor.py` | Local editor to refine zones and set each zone's defender Operator style |
| `pipeline/scout.py` | Static report (markdown + charts) for one team on one map |
| `app/api.py` | Local API (FastAPI) |
| `web/` | Interface (React + Vite) |
| `zones/` | Hand-checked map annotations: polygons in game coordinates, not GRID data |

## Definitions

- **Round type** (per team): pistol = rounds 1 and 13; eco = no rifles and team equipment under 8,000;
  full buy = at least 4 rifles or Operators; force = everything else.
- **Time in round**: seconds after freeze time ends (negative = buy phase).
- **Setup utility**: a Sentinel ability used before 5 s into the round.
- **Operator style**: the defender Op style of the zone the sniper stood in (aggressive = past the site, in attacker space).

## Data license

The GRID data may only be used for this hackathon and must not be committed or redistributed.
`derived/` and `out/` are git-ignored for that reason; nothing derived from the data is ever published online.
