"""Builds derived/c9scout.duckdb from derived/*.parquet, the GRID meta tables and zones/*.json.

Usage: python pipeline/build_db.py
Re-run it after editing zones (takes well under a minute). Open the .duckdb file in DataGrip to explore.

Tables
  series, games, teams, players, rosters   from the GRID repo's index and meta/ tables
  rounds        one row per round: map, patch, date, circuit, sides, winner, economy and round type per side
  loadouts      one row per player per round, at the end of freeze time
  casts         ability casts, with time in round and callout zone
  kills         kills, with weapon, time in round, killer/victim zones and the killer zone's defender Op style
  plants        spike plants, with time in round, zone and site
"""
import csv, os, sys
import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from zones import Zones

DERIVED = "derived"
DB = os.path.join(DERIVED, "c9scout.duckdb")
STORAGE_VERSION = "v1.1.0"
RIFLES = ("vandal", "phantom", "operator", "guardian", "odin", "ares", "outlaw", "bulldog")


def data_dir():
    return os.environ.get("STL_DATA_DIR", os.path.join("..", "stl-hackathon-2026-grid-starter"))


def circuit(event):
    return "GC" if event.startswith("Game Changers") else "VCT"


def label(df, xcol, ycol, out, styles=None):
    """Adds the callout zone (and optionally its defender Op style) of each point, map by map."""
    df[out] = None
    if styles:
        df[styles] = None
    for m, idx in df.groupby("map").groups.items():
        z = Zones.for_map(m)
        if not z:
            continue
        sub = df.loc[idx]
        ok = sub[xcol].notna() & sub[ycol].notna()
        names = np.full(len(sub), None, dtype=object)
        names[ok.values] = z.label(sub.loc[ok, xcol].values, sub.loc[ok, ycol].values, {"callout", "other"})
        df.loc[idx, out] = names
        if styles:
            df.loc[idx, styles] = z.style_of(names)
    return df


def main():
    src = data_dir()
    os.makedirs(DERIVED, exist_ok=True)
    if os.path.exists(DB):
        os.remove(DB)
    # Written in an older storage format so DataGrip's DuckDB driver (1.x) can open it too
    con = duckdb.connect()
    con.execute(f"ATTACH '{DB}' AS scout (STORAGE_VERSION '{STORAGE_VERSION}')")
    con.execute("USE scout")
    P = lambda n: pd.read_parquet(os.path.join(DERIVED, f"{n}.parquet"))

    # ---- meta
    series = pd.read_csv(os.path.join(src, "val", "series.csv"), dtype=str)
    series["circuit"] = series.event.map(circuit)
    series["date"] = pd.to_datetime(series.scheduled_start).dt.date
    con.register("s", series[["series_id", "event", "stage", "date", "circuit", "teams"]])
    con.execute("create table series as select * from s")
    meta = lambda f: pd.read_csv(os.path.join(src, "meta", f), dtype=str).query("title == 'val'").drop(columns="title")
    for name, f in (("games", "games.csv"), ("teams", "teams.csv"), ("players", "players.csv"), ("rosters", "rosters.csv")):
        con.register("t", meta(f))
        con.execute(f"create table {name} as select * from t")
        con.unregister("t")

    # ---- rounds + economy
    rounds = P("rounds")
    loadouts = P("loadouts").rename(columns={"primary": "primary_weapon"})
    loadouts = loadouts.drop_duplicates(["game_id", "round", "player_id"])
    con.register("r", rounds); con.register("l", loadouts)
    con.execute("create table loadouts as select * exclude (session) from l")
    con.execute(f"""
        create table rounds as
        with eco as (
            select game_id, round, team_id, sum(loadout_value) as team_value,
                   count(*) filter (where primary_weapon in {RIFLES}) as rifles,
                   count(*) filter (where primary_weapon = 'operator') as ops
            from loadouts group by all),
        typed as (
            select *, case when round in (1, 13) then 'pistol'
                           when rifles = 0 and team_value < 8000 then 'eco'
                           when rifles >= 4 then 'full'
                           else 'force' end as round_type
            from eco)
        select r.series_id, r.game_id, r.round, r.map, g.patch, s.date, s.event, s.circuit,
               r.round_start, r.freeze_end, r.attacker_team, r.defender_team, r.winner_team, r.win_type,
               a.team_value as atk_value, a.round_type as atk_type, a.ops as atk_ops,
               d.team_value as def_value, d.round_type as def_type, d.ops as def_ops
        from r
        join games g on g.game_id = r.game_id and g.session_valid = 'True'
        join series s on s.series_id = r.series_id
        left join typed a on a.game_id = r.game_id and a.round = r.round and a.team_id = r.attacker_team
        left join typed d on d.game_id = r.game_id and d.round = r.round and d.team_id = r.defender_team
    """)

    # ---- events: time in round + zones
    fz = rounds.set_index(["game_id", "round"]).freeze_end
    def t_rel(df):
        key = pd.MultiIndex.from_arrays([df.game_id, df["round"]])
        df["t_rel"] = df.ts.values - fz.reindex(key).values
        return df

    casts = t_rel(P("casts"))
    casts["px"], casts["py"] = casts.sx.fillna(casts.x), casts.sy.fillna(casts.y)
    casts = label(casts, "px", "py", "zone")
    kills = t_rel(P("kills"))
    kills = label(kills, "x", "y", "zone", styles="op_style")
    kills = label(kills, "vx", "vy", "victim_zone")
    plants = t_rel(P("plants"))
    plants = label(plants, "x", "y", "zone")
    plants["site"] = plants.zone.str.extract(r"^([ABC]) ", expand=False)
    for name, df in (("casts", casts), ("kills", kills), ("plants", plants)):
        con.register("t", df.drop(columns=["session"], errors="ignore"))
        con.execute(f"create table {name} as select * from t")
        con.unregister("t")
    for name in ("rounds", "loadouts", "casts", "kills", "plants", "series", "games", "teams"):
        print(f"{name:9s} {con.execute(f'select count(*) from {name}').fetchone()[0]:>9,}")
    con.execute("USE memory")
    con.execute("DETACH scout")
    con.close()
    print("wrote", DB)


if __name__ == "__main__":
    main()
