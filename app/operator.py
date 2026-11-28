"""Operator tab: how a team uses the Operator on one map, on defense and on attack.

- Op rounds: rounds in which at least one player held an Operator at the end of freeze time
- holders: who held it; a possession shift = a map in which more than one player held it
- Op kills: kills with the Operator, where the sniper stood (zone and, on defense, the zone's Op style),
  how early, and how often they open the round
- Op lost: rounds in which an Op holder died, as a share of Op rounds
Every rate is compared with every other team on the same map, side and circuit.
"""
from collections import Counter, defaultdict

from app.common import SIDE_COLUMNS, strength, team_rounds_sql, wilson

BUCKETS = [(0, 10), (10, 20), (20, 30), (30, 45), (45, 60), (60, 200)]
BUCKET_LABELS = ["0–10 s", "10–20 s", "20–30 s", "30–45 s", "45–60 s", "60 s+"]


def _bucket(t):
    for i, (lo, hi) in enumerate(BUCKETS):
        if t is not None and lo <= t < hi:
            return i
    return None


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def _rate(k, n, base):
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": k / n if n else None, "ci": [lo, hi], "league": base,
            "strength": strength(k, n, base) if n and base is not None else "weak"}


def side_report(q, team_id, map_name, side, round_types=None, since=None, roster=None):
    team_col, _ = SIDE_COLUMNS[side]
    grid_side = "defender" if side == "defense" else "attacker"
    tr_sql, tr_params = team_rounds_sql(round_types, since, roster, side)
    base = [team_id, map_name] + tr_params
    rounds = q(tr_sql, base)
    n = len(rounds)
    if not n:
        return {"rounds": 0}
    circuit = Counter(r["circuit"] for r in rounds).most_common(1)[0][0]
    keys = {(r["game_id"], r["round"]) for r in rounds}

    holders = q(f"""
        with tr as ({tr_sql})
        select l.game_id, l.round, l.player_id, l.player, l.character
        from loadouts l join tr on tr.game_id = l.game_id and tr.round = l.round
        where l.team_id = ? and l.primary_weapon = 'operator'
    """, base + [team_id])
    op_keys = {(h["game_id"], h["round"]) for h in holders}
    holder_ids = {(h["game_id"], h["round"], h["player_id"]) for h in holders}

    kills = q(f"""
        with tr as ({tr_sql})
        select k.game_id, k.round, k.player, k.x, k.y, k.vx, k.vy, k.t_rel, k.first_kill,
               coalesce(k.zone, '(outside zones)') as zone, k.op_style
        from kills k join tr on tr.game_id = k.game_id and tr.round = k.round
        where k.team_id = ? and k.weapon = 'operator'
    """, base + [team_id])
    deaths_all = q(f"""
        with tr as ({tr_sql})
        select k.game_id, k.round, k.victim_id, k.victim, k.vx, k.vy, k.t_rel,
               coalesce(k.victim_zone, '(outside zones)') as zone
        from kills k join tr on tr.game_id = k.game_id and tr.round = k.round
        where k.victim_team = ?
    """, base + [team_id])
    deaths = [d for d in deaths_all if (d["game_id"], d["round"], d["victim_id"]) in holder_ids]

    # ---- league, same map / side / circuit, every other team, all dates
    other_ops = "def_ops" if side == "defense" else "atk_ops"
    lg = q(f"""
        select count(*) as rounds, count(*) filter (where {other_ops} > 0) as op_rounds
        from rounds where map = ? and circuit = ? and {team_col} <> ?
    """, [map_name, circuit, team_id])[0]
    lg_kills = q(f"""
        select k.t_rel, k.first_kill, k.op_style from kills k
        join rounds r on r.game_id = k.game_id and r.round = k.round and r.{team_col} = k.team_id
        where r.map = ? and r.circuit = ? and k.team_id <> ? and k.weapon = 'operator'
    """, [map_name, circuit, team_id])
    lg_lost = q(f"""
        select count(distinct k.game_id || '-' || k.round || '-' || k.victim_team) as lost
        from kills k
        join rounds r on r.game_id = k.game_id and r.round = k.round and r.{team_col} = k.victim_team
        join loadouts l on l.game_id = k.game_id and l.round = k.round and l.player_id = k.victim_id
        where r.map = ? and r.circuit = ? and k.victim_team <> ? and l.primary_weapon = 'operator'
    """, [map_name, circuit, team_id])[0]["lost"]

    lg_rate = lg["op_rounds"] / lg["rounds"] if lg["rounds"] else None
    lg_lost_rate = lg_lost / lg["op_rounds"] if lg["op_rounds"] else None
    lg_first = sum(1 for k in lg_kills if k["first_kill"]) / len(lg_kills) if lg_kills else None
    styled = [k for k in lg_kills if k["op_style"]]
    lg_aggr = sum(1 for k in styled if k["op_style"] == "aggressive") / len(styled) if styled else None

    # ---- holders and possession shifts
    by_player = defaultdict(lambda: {"rounds": set(), "agents": Counter()})
    per_map = defaultdict(set)
    for h in holders:
        p = by_player[h["player"]]
        p["rounds"].add((h["game_id"], h["round"]))
        p["agents"][h["character"]] += 1
        per_map[h["game_id"]].add(h["player"])
    holder_rows = sorted(({"player": pl, "rounds": len(v["rounds"]), "agent": v["agents"].most_common(1)[0][0]}
                          for pl, v in by_player.items()), key=lambda r: -r["rounds"])

    # ---- kills by zone
    zones = defaultdict(lambda: {"kills": 0, "first": 0, "t": [], "style": None})
    for k in kills:
        z = zones[k["zone"]]
        z["kills"] += 1
        z["first"] += int(bool(k["first_kill"]))
        z["t"].append(k["t_rel"])
        z["style"] = k["op_style"]
    zone_rows = sorted(({"zone": zn, "kills": v["kills"], "first_kills": v["first"], "median_t": _median(v["t"]),
                         "style": v["style"] if side == "defense" else None}
                        for zn, v in zones.items()), key=lambda r: -r["kills"])
    death_zones = Counter(d["zone"] for d in deaths).most_common(6)

    # ---- timing histogram, team vs league share
    team_hist = Counter(_bucket(k["t_rel"]) for k in kills)
    lg_hist = Counter(_bucket(k["t_rel"]) for k in lg_kills)
    hist = [{"label": BUCKET_LABELS[i],
             "team": team_hist[i] / len(kills) if kills else 0,
             "league": lg_hist[i] / len(lg_kills) if lg_kills else 0,
             "team_kills": team_hist[i]} for i in range(len(BUCKETS))]

    rounds_with_kill = len({(k["game_id"], k["round"]) for k in kills})
    styled_team = [k for k in kills if k["op_style"]] if side == "defense" else []
    lost = len({(d["game_id"], d["round"]) for d in deaths})
    return {
        "rounds": n, "maps": len({r["game_id"] for r in rounds}), "circuit": circuit,
        "op_rounds": _rate(len(op_keys & keys), n, lg_rate),
        "holders": holder_rows,
        "shifts": {"maps_with_op": len(per_map), "maps_shared": sum(1 for s in per_map.values() if len(s) > 1)},
        "kills": {"total": len(kills), "rounds_with_kill": rounds_with_kill,
                  "median_t": _median(k["t_rel"] for k in kills),
                  "league_median_t": _median(k["t_rel"] for k in lg_kills),
                  "first": _rate(sum(1 for k in kills if k["first_kill"]), len(kills), lg_first),
                  "aggressive": _rate(sum(1 for k in styled_team if k["op_style"] == "aggressive"),
                                      len(styled_team), lg_aggr) if side == "defense" else None},
        "lost": _rate(lost, len(op_keys & keys), lg_lost_rate),
        "zones": zone_rows, "death_zones": [{"zone": z, "deaths": c} for z, c in death_zones],
        "timing": hist,
        "points": {"kills": [[round(k["x"]), round(k["y"]), round(k["vx"]), round(k["vy"]),
                              round(k["t_rel"]) if k["t_rel"] is not None else None, bool(k["first_kill"])]
                             for k in kills if k["x"] is not None and k["vx"] is not None],
                   "deaths": [[round(d["vx"]), round(d["vy"]), round(d["t_rel"]) if d["t_rel"] is not None else None]
                              for d in deaths if d["vx"] is not None]},
    }


def operator(q, team_id, map_name, round_types=None, since=None, roster=None):
    return {side: side_report(q, team_id, map_name, side, round_types, since, roster)
            for side in ("defense", "attack")}
