# C9 Scout: VALORANT opponent scouting (Sky's The Limit 2026)

![C9 Scout](docs/img/cover.png)

A local web app that builds a pre-match scouting dossier for Cloud9's VALORANT and Game Changers coaches.
Pick an opponent, then a map:

- **Summary**: the few numbers that set them apart from every other team on that map, and anti-strat advice
  from the rules in `rules/antistrat.yaml`
- **Defense**: where they set up Sentinel utility, zone by zone, and their recurring setups
- **Attack**: which site they hit, how fast they plant, who takes the opening duel and where
- **Operator**: how often they buy it on each side, who holds it, where it kills from, when, and where it dies

The team page also lists, map by map, their most readable habits; on a Cloud9 team it becomes a self-scout
("what opponents can read about you"). The Summary tab prints as a one-page brief for the players (Print brief).

Every number shows the rounds it comes from and the rate of every other team on the same map,
with a verdict (above or below the league, typical, too close to call, few rounds).

Getting around: press `/` to search a team (Enter opens the first match, old team names match too), `1`–`4` to
switch map tabs. Filters (round type, last 6 months, current lineup) live in the URL, so they survive a reload,
a map switch and a shared link.

## Run it

1. Clone the GRID data **next to** this repo (never inside it), or set `STL_DATA_DIR` to its path:
   `git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter ../stl-hackathon-2026-grid-starter`
2. `pip install -r requirements.txt` (Python 3.11+)
3. `python run.py`

The first run installs any missing Python package, extracts the 857 VALORANT series (~15-20 min) and builds a
DuckDB database in `derived/`; later runs start in a couple of seconds, and the database rebuilds itself when
the zones change. The app opens at http://127.0.0.1:8000.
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
| `app/defense.py`, `app/attack.py`, `app/operator.py` | One module per map tab; shared rules in `app/common.py` |
| `web/` | Interface (React + Vite) |
| `zones/` | Hand-checked map annotations: polygons in game coordinates, not GRID data |
| `rules/antistrat.yaml` | Anti-strat rules written by a player: which tendency triggers which advice |

## Method

The full methodology is in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Definitions

- **Round type** (per team): pistol = rounds 1 and 13; eco = no rifles and team equipment under 8,000;
  full buy = at least 4 rifles or Operators; force = everything else.
- **Time in round**: seconds after freeze time ends (negative = buy phase).
- **Setup utility**: a Sentinel ability used before 5 s into the round.
- **Operator style**: the defender Op style of the zone the sniper stood in (aggressive = past the site, in attacker space).
- **Opening duel**: the round's first kill; the spot is where the team's player stood.
- **League rate**: every other team on the same map, side and circuit, all dates.
- **Verdict**: above/below league = 30+ rounds and the league rate outside the team's 95% Wilson interval;
  leans above/below = 10+ rounds and outside; typical = 30+ rounds and inside; too close to call = 10-29 rounds and inside;
  few rounds = under 10.
- **Tendency** (Summary tab): a rate with 10+ rounds, at least 8 points from the league and the league outside the
  95% interval; an "above" tendency needs the event in 5+ rounds, a "below" one an expected league count of 5+.
  Ranked by distance from the league in standard errors, at most two of the same kind in the top five.
  Utility zones in a spawn are skipped: that is where it was thrown from, not where it landed.

## Data license

The GRID data may only be used for this hackathon and must not be committed or redistributed.
`derived/` and `out/` are git-ignored for that reason; nothing derived from the data is ever published online.
