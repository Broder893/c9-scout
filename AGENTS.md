# C9 Scout: notes for coding agents

Local web app that scouts VALORANT opponents for Cloud9's coaches (Sky's The Limit 2026 hackathon).
Python pipeline + DuckDB + FastAPI backend, React + Vite frontend. Read README.md for the user-facing view.

## Hard rules

- **Never commit, upload or print GRID data or anything derived from it.** That means the
  `stl-hackathon-2026-grid-starter/` repo next to this one, `derived/` (parquet, `c9scout.duckdb`), `out/`,
  and any file with real match rows. Tests use small hand-made fixtures, never rows copied from the data.
- `rules/antistrat.yaml` is the player's anti-strat playbook. Do not rewrite its advice or flip `reviewed`
  without being asked; adding a new draft rule (`reviewed: false`) is fine.
- `zones/` holds hand-checked map annotations (polygons in game coordinates). Do not regenerate or
  overwrite `zones/<map>.json` without being asked: the Operator style of each zone is a human decision.
- Keep `web/dist` committed and rebuilt (`cd web && npm run build`) whenever `web/src` changes:
  judges run the app with Python only.

## Layout

| Path | Role |
|---|---|
| `pipeline/extract.py` | GRID feeds → `derived/*.parquet` (slow, ~15 min) |
| `pipeline/build_db.py` | parquet + meta + zones → `derived/c9scout.duckdb` (~15 s, DuckDB v1.1 storage format) |
| `pipeline/mapbg.py` | ghost map built from positions; cached as PNG in `derived/cache/` by the API |
| `pipeline/zones.py` | point-in-polygon labelling with a 4 m snap for wall-adjacent spots |
| `app/api.py` | FastAPI routes under `/api`, serves `web/dist` at `/` |
| `app/summary.py` | Summary tab: ranks tendencies across the other tabs and applies `rules/antistrat.yaml` |
| `app/defense.py`, `app/operator.py`, `app/attack.py` | one module per map tab; each takes `q(sql, params) -> list[dict]` so it can be tested with a fake `q` |
| `web/src/route.ts` | hash routes `#/team/<id>/map/<map>/<tab>?rt=&p=&r=`: filters live in the URL |
| `web/src/Home.tsx` | landing page (Cloud9 self-scout, recent opponents, how to read a number) |
| `web/src/MapView.tsx` | map page with the Summary / Defense / Attack / Operator tabs |
| `tests/` | pytest, run with `python -m pytest` |
| `sql/explore.sql` | queries for DataGrip |
| `docs/METHODOLOGY.md` | method write-up for the judges |

## Conventions

- Every number shown to a coach carries its sample: `k of n` rounds, plus the league rate where it makes sense
  (same map, same circuit, every other team). Use `wilson()`, `strength()` and `team_rounds_sql()` from `app/common.py`.
- Time in round = seconds after freeze time ends (`t_rel`; negative = buy phase).
- Round type per team: pistol = rounds 1 and 13; eco = no rifles and team equipment under 8,000;
  full = 4+ rifles or Operators; force = the rest.
- Interface copy is English, sentence case, plain words. No new UI library: plain CSS in `web/src/index.css`.

## Commands

- Run the app: `python run.py` (PyCharm run configuration "C9 Scout")
- Rebuild the database after changing zones or `build_db.py`: `python pipeline/build_db.py`
- Tests: `python -m pytest`
- Frontend dev server: `cd web && npm run dev` (with the API running on :8000)
