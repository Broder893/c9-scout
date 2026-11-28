"""Estrae da ogni serie VALORANT GRID: round, loadout a fine freezetime, cast di abilità, kill, pickup/drop di armi.

Usage: python pipeline/extract.py [--limit N]
Reads STL_DATA_DIR (default ../stl-hackathon-2026-grid-starter), writes to derived/ (git-ignored).
Output (parquet, da NON committare): rounds, loadouts, casts, kills, items.
"""
import csv, io, json, sys, os
from datetime import datetime
from multiprocessing import Pool

import zstandard as zstd
import pandas as pd

PRIMARY = {"operator", "odin", "marshal", "outlaw", "vandal", "phantom", "guardian", "bulldog",
           "ares", "judge", "bucky", "spectre", "stinger"}


def read_jsonl_zst(path):
    with open(path, "rb") as fh:
        for line in io.TextIOWrapper(zstd.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            yield json.loads(line)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def game_id_of(e):
    games = (e.get("seriesStateDelta") or {}).get("games") or []
    return games[0]["id"] if games else None


def player_game_state(side_obj):
    st = side_obj.get("state") or {}
    return st, st.get("game") or {}


def process(args):
    data_dir, sid, file_rel, supp_rel = args
    rounds, loadouts, casts, kills, items, plants = [], [], [], [], [], []
    rolled_back = set()
    maps = {}            # game -> map name
    roster = {}          # (game, player) -> character
    team_names = {}
    cur = {"game": None, "round": None, "freeze_end": None, "round_start": None, "session": 0}
    round_rows = {}      # (session, game, round) -> row

    for env in read_jsonl_zst(os.path.join(data_dir, file_rel)):
        t_env = ts(env["occurredAt"])
        for e in env["events"]:
            typ = e["type"]
            if typ == "grid-started-feed":
                cur["session"] += 1
            if typ == "series-!started-game":
                rolled_back.add(e["target"]["id"])
                continue
            g = game_id_of(e) or cur["game"]
            if e.get("includesFullState"):
                s = e.get("seriesState") or {}
                for t in s.get("teams") or []:
                    team_names[t["id"]] = t.get("name")
                for gm in s.get("games") or []:
                    if gm.get("map"):
                        maps[gm["id"]] = gm["map"].get("name")
                    for tm in gm.get("teams") or []:
                        for p in tm.get("players") or []:
                            if p.get("character"):
                                roster[(gm["id"], p["id"])] = p["character"]["id"]
            if typ == "series-started-game":
                cur.update(game=e["target"]["id"], round=None, freeze_end=None)
            elif typ == "game-started-round":
                rn = e["target"]["stateDelta"]["sequenceNumber"]
                cur.update(game=e["actor"]["id"], round=rn, freeze_end=None, round_start=t_env)
                round_rows[(cur["session"], cur["game"], rn)] = dict(
                    series_id=sid, session=cur["session"], game_id=cur["game"], round=rn,
                    round_start=t_env, freeze_end=None, winner_team=None, win_type=None,
                    attacker_team=None, defender_team=None)
            elif typ == "round-ended-freezetime":
                cur["freeze_end"] = t_env
                key = (cur["session"], cur["game"], cur["round"])
                if key in round_rows:
                    round_rows[key]["freeze_end"] = t_env
                s = e.get("seriesState") or {}
                for gm in s.get("games") or []:
                    if gm["id"] != cur["game"]:
                        continue
                    for tm in gm.get("teams") or []:
                        if key in round_rows:
                            round_rows[key][f"{tm['side']}_team"] = tm["id"]
                        for p in tm.get("players") or []:
                            inv = {it["id"] for it in (p.get("inventory") or {}).get("items") or []}
                            prim = sorted(inv & PRIMARY)
                            pos = p.get("position") or {}
                            loadouts.append(dict(
                                series_id=sid, session=cur["session"], game_id=cur["game"], round=cur["round"],
                                team_id=tm["id"], side=tm["side"], player_id=p["id"], player=p.get("name"),
                                character=(p.get("character") or {}).get("id"),
                                primary=prim[0] if prim else None, items=";".join(sorted(inv)),
                                money=p.get("money"), loadout_value=p.get("loadoutValue"),
                                x=pos.get("x"), y=pos.get("y")))
            elif typ == "team-won-round":
                key = (cur["session"], cur["game"], e["target"]["stateDelta"]["sequenceNumber"])
                if key in round_rows:
                    round_rows[key]["winner_team"] = e["actor"]["id"]
                    round_rows[key]["win_type"] = (e["actor"]["stateDelta"].get("round") or {}).get("winType")
            elif typ in ("player-used-ability", "player-killed-player", "player-pickedUp-item", "player-dropped-item",
                         "player-completed-plantBomb"):
                st, gs = player_game_state(e["actor"])
                pos = gs.get("position") or {}
                base = dict(series_id=sid, session=cur["session"], game_id=g, round=cur["round"],
                            ts=t_env, t_round=(t_env - cur["freeze_end"]) if cur["freeze_end"] else None,
                            player_id=e["actor"]["id"], player=st.get("name"), team_id=st.get("teamId"),
                            side=st.get("side"), x=pos.get("x"), y=pos.get("y"))
                if typ == "player-used-ability":
                    casts.append(dict(base, event_id=e["id"], ability=e["target"]["id"]))
                elif typ == "player-killed-player":
                    rd = (e["actor"].get("stateDelta") or {}).get("round") or {}
                    wk = list((rd.get("weaponKills") or {}).keys())
                    vst, vgs = player_game_state(e["target"])
                    vpos = vgs.get("position") or {}
                    kills.append(dict(base, weapon=wk[0] if wk else None, first_kill=bool(rd.get("firstKill")),
                                      victim_id=e["target"]["id"], victim=vst.get("name"),
                                      victim_team=vst.get("teamId"), vx=vpos.get("x"), vy=vpos.get("y")))
                elif typ == "player-completed-plantBomb":
                    plants.append(base)
                else:
                    it = e["target"]["id"]
                    if it in PRIMARY:
                        items.append(dict(base, action=e["action"], item=it))

    dfs = {}
    for name, rows in (("rounds", list(round_rows.values())), ("loadouts", loadouts),
                       ("casts", casts), ("kills", kills), ("items", items), ("plants", plants)):
        df = pd.DataFrame(rows)
        if len(df) and "game_id" in df:
            df = df[~df["game_id"].isin(rolled_back)]
        dfs[name] = df
    for name in ("rounds", "casts", "kills", "items", "loadouts", "plants"):
        df = dfs[name]
        if len(df):
            df["map"] = df["game_id"].map(maps)
    if len(dfs["casts"]):
        c = dfs["casts"]
        c["character"] = [roster.get((g, p)) for g, p in zip(c["game_id"], c["player_id"])]
        # join supplemento: posizione 3D precisa e direzione di mira
        if supp_rel:
            sp = {}
            for r in read_jsonl_zst(os.path.join(data_dir, supp_rel)):
                if r.get("in_grid") and r.get("grid_event_id"):
                    q = r.get("quality")
                    src = r.get("interpolated")
                    if q == "gap_exceeded":
                        fb, fa = r.get("frame_before"), r.get("frame_after")
                        cand = [f for f in (fb, fa) if f]
                        src = min(cand, key=lambda f: abs(f["offset_ms"])) if cand else None
                    if src:
                        sp[r["grid_event_id"]] = (src["position"]["x"], src["position"]["y"], src["position"]["z"],
                                                  src["view"]["x"], src["view"]["y"], src["view"]["z"], q, r.get("slot"))
            cols = ["sx", "sy", "sz", "vx", "vy", "vz", "quality", "slot"]
            vals = [sp.get(i, (None,) * 8) for i in c["event_id"]]
            for j, col in enumerate(cols):
                c[col] = [v[j] for v in vals]
    if len(dfs["kills"]):
        k = dfs["kills"]
        k["character"] = [roster.get((g, p)) for g, p in zip(k["game_id"], k["player_id"])]
    dfs["teams"] = pd.DataFrame([dict(series_id=sid, team_id=k, team_name=v) for k, v in team_names.items()])
    return dfs


def main():
    data_dir = os.environ.get("STL_DATA_DIR", os.path.join("..", "stl-hackathon-2026-grid-starter"))
    out_dir = "derived"
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(data_dir, "val", "series.csv"), newline="", encoding="utf-8") as f:
        series = list(csv.DictReader(f))
    if limit:
        series = series[:limit]
    jobs = [(data_dir, s["series_id"], s["file"], s["ability_supplement"] or None) for s in series]
    out = {k: [] for k in ("rounds", "loadouts", "casts", "kills", "items", "plants", "teams")}
    workers = int(os.environ.get("C9_WORKERS", min(4, os.cpu_count() or 1)))  # 4 keeps memory low on 8 GB laptops
    with Pool(workers) as pool:
        for i, dfs in enumerate(pool.imap_unordered(process, jobs, chunksize=2)):
            for k, df in dfs.items():
                if len(df):
                    out[k].append(df)
            if i % 100 == 0:
                print(f"{i}/{len(jobs)}", flush=True)
    for k, parts in out.items():
        if not parts:
            continue
        df = pd.concat(parts, ignore_index=True)
        df.to_parquet(os.path.join(out_dir, f"{k}.parquet"), index=False)
        print(k, len(df))


if __name__ == "__main__":
    main()
