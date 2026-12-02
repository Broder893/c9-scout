"""C9 Scout local API. Serves JSON under /api and the built web app at /.

Start it with `python run.py` from the project root.
"""
import io, json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import lru_cache
from typing import List, Literal, Optional

import duckdb
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
DB = os.path.join(ROOT, "derived", "c9scout.duckdb")
WEB = os.path.join(ROOT, "web", "dist")

from app.attack import attack as attack_tab  # noqa: E402
from app.common import ROUND_TYPES  # noqa: E402
from app.defense import defense as defense_tab  # noqa: E402
from app.operator import operator as operator_tab  # noqa: E402
from app.summary import summary as summary_tab  # noqa: E402

@asynccontextmanager
async def lifespan(_app):
    _prewarm()
    yield


app = FastAPI(title="C9 Scout", lifespan=lifespan)


def q(sql, params=None):
    """Runs a read-only query and returns a list of dicts."""
    with duckdb.connect(DB, read_only=True) as con:
        cur = con.execute(sql, params or [])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


@app.get("/api/health")
def health():
    return {"ok": os.path.exists(DB)}


@lru_cache(maxsize=1)
def known_maps():
    """Maps that have rounds in the database."""
    return frozenset(r["map"] for r in q("select distinct map from rounds"))


def _check_map(map_name):
    if map_name not in known_maps():
        raise HTTPException(404, f"no rounds on map '{map_name}'")


@app.get("/api/teams")
def teams():
    """Every team with at least one valid map, newest activity first."""
    return q("""
        with t as (
            select attacker_team as team_id, game_id, circuit, date from rounds
            union all
            select defender_team, game_id, circuit, date from rounds)
        select t.team_id, any_value(tm.name) as name, any_value(tm.other_names) as other_names,
               mode(t.circuit) as circuit,
               count(distinct t.game_id) as maps, max(t.date) as last_played
        from t join teams tm using (team_id)
        group by t.team_id
        order by last_played desc, maps desc
    """)


@app.get("/api/teams/{team_id}")
def team(team_id: str):
    info = q("select team_id, name, other_names from teams where team_id = ?", [team_id])
    if not info:
        raise HTTPException(404, "team not found")
    latest = q("""
        select r.game_id, r.date, r.map, r.event from rounds r
        where ? in (r.attacker_team, r.defender_team)
        order by r.date desc, r.round_start desc limit 1
    """, [team_id])
    roster = q("""
        select player_id, player_name, character_name from rosters
        where game_id = ? and team_id = ? order by player_name
    """, [latest[0]["game_id"], team_id]) if latest else []
    maps = q("""
        with per_round as (
            select map, game_id, date,
                   case when attacker_team = ? then 'attack' else 'defense' end as side,
                   (winner_team = ?)::int as won
            from rounds where ? in (attacker_team, defender_team)),
        per_map as (
            select g.map, g.game_id, (g.winner_team_id = ?)::int as won
            from games g where g.session_valid = 'True' and ? in (g.team1_id, g.team2_id))
        select p.map,
               count(distinct p.game_id) as maps_played,
               (select sum(won) from per_map m where m.map = p.map) as maps_won,
               avg(won) filter (where side = 'attack') as atk_round_win,
               avg(won) filter (where side = 'defense') as def_round_win,
               count(*) filter (where side = 'attack') as atk_rounds,
               count(*) filter (where side = 'defense') as def_rounds,
               max(date) as last_played
        from per_round p group by p.map order by maps_played desc
    """, [team_id] * 5)
    return {**info[0], "latest": latest[0] if latest else None, "roster": roster, "maps": maps}


CACHE = os.path.join(ROOT, "derived", "cache")
_bg_lock = threading.Lock()


@lru_cache(maxsize=32)
def _background_png(map_name):
    """The ghost map and its extent. Built once from the positions (a few seconds), then kept on disk in
    derived/cache so later starts are instant. The cache is rebuilt when the database or pipeline/mapbg.py is newer."""
    png_path, ext_path = os.path.join(CACHE, f"bg_{map_name}.png"), os.path.join(CACHE, f"bg_{map_name}.json")
    if os.path.exists(png_path) and os.path.exists(ext_path) and os.path.getmtime(png_path) >= max(
            os.path.getmtime(DB), os.path.getmtime(os.path.join(ROOT, "pipeline", "mapbg.py"))):
        return open(png_path, "rb").read(), json.load(open(ext_path))
    from mapbg import ghost_image
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with _bg_lock:  # matplotlib's image writer is not thread-safe
        img, ext = ghost_image(os.path.join(ROOT, "derived"), map_name)
        buf = io.BytesIO()
        plt.imsave(buf, img, format="png")
    ext = [float(v) for v in ext]
    os.makedirs(CACHE, exist_ok=True)
    open(png_path, "wb").write(buf.getvalue())
    json.dump(ext, open(ext_path, "w"))
    return buf.getvalue(), ext


def _prewarm():
    """Build the map backgrounds in the background, so no page waits for one."""
    if os.path.exists(DB):
        threading.Thread(target=lambda: [_background_png(m) for m in sorted(known_maps())], daemon=True).start()


@app.get("/api/maps/{map_name}/background.png")
def background(map_name: str):
    _check_map(map_name)
    png, _ = _background_png(map_name)
    return Response(png, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/maps/{map_name}/zones")
def map_zones(map_name: str):
    """Map extent (game cm) for the background image, and the zones drawn on it."""
    _check_map(map_name)
    _, ext = _background_png(map_name)
    path = os.path.join(ROOT, "zones", f"{map_name}.json")
    zones = json.load(open(path, encoding="utf-8"))["zones"] if os.path.exists(path) else []
    return {"map": map_name, "extent": [round(float(v), 1) for v in ext], "zones": zones}


def _filters(team_id, period, roster):
    since = None
    if period == "6m":
        last = q("select max(date) as d from rounds where ? in (attacker_team, defender_team)", [team_id])[0]["d"]
        since = last - timedelta(days=182) if last else None
    players = None
    if roster == "current":
        players = [r["player_id"] for r in q("""
            select player_id from rosters where team_id = ? and game_id = (
                select r.game_id from rounds r where ? in (r.attacker_team, r.defender_team)
                order by r.date desc, r.round_start desc limit 1)""", [team_id, team_id])] or None
    return since, players


TABS = {"summary": summary_tab, "defense": defense_tab, "attack": attack_tab, "operator": operator_tab}


@lru_cache(maxsize=512)
def _tab_cached(tab, team_id, map_name, types, since, players):
    """The data is read-only while the app runs, so every tab result can be cached."""
    return TABS[tab](q, team_id, map_name, list(types) if types else None, since, list(players) if players else None)


@app.get("/api/teams/{team_id}/maps/{map_name}/{tab}")
def map_tab(team_id: str, map_name: str, tab: str,
            round_type: Optional[List[str]] = Query(None),
            period: Literal["all", "6m"] = "all", roster: Literal["all", "current"] = "all"):
    """One map tab (summary, defense, attack or operator) for a team. round_type: pistol, eco, force, full
    (repeatable); period: all | 6m (six months before the team's last game); roster: all | current."""
    if tab not in TABS:
        raise HTTPException(404, "unknown tab")
    _check_map(map_name)
    types = tuple(sorted(t for t in (round_type or []) if t in ROUND_TYPES)) or None
    since, players = _filters(team_id, period, roster)
    out = dict(_tab_cached(tab, team_id, map_name, types, since, tuple(players) if players else None))
    out["filters"] = {"round_type": list(types or []), "period": period, "roster": roster,
                      "since": str(since) if since else None}
    return out


@app.get("/api/teams/{team_id}/readability")
def readability(team_id: str):
    """Self-scouting: for each map the team played, how many clear habits stand out from the league,
    and the strongest ones. Same rules as the Summary tab, all rounds and all dates."""
    maps = team(team_id)["maps"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        summaries = list(pool.map(lambda m: _tab_cached("summary", team_id, m["map"], None, None, None), maps))
    out = []
    for m, s in zip(maps, summaries):
        habits = s["tendencies"] + s["more"]
        out.append({"map": m["map"], "maps_played": m["maps_played"], "rounds": s["rounds"],
                    "habits": len(habits),
                    "top": [{"text": t["text"], "k": t["k"], "n": t["n"], "rate": t["rate"], "league": t["league"],
                             "tab": t["tab"], "direction": t["direction"]} for t in s["tendencies"][:2]]})
    out.sort(key=lambda r: (r["maps_played"] < 3, -r["habits"]))
    return {"team_id": team_id, "maps": out}


if os.path.isdir(WEB):
    app.mount("/assets", StaticFiles(directory=os.path.join(WEB, "assets")), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        return FileResponse(os.path.join(WEB, "index.html"))
