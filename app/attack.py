"""Attack tab: which site a team hits on one map, how fast, and who opens the round.

- site split: share of the team's plants on each site, and rounds without a plant
- pace: seconds into the round at the plant (fast < 30 s, mid 30-60 s, late 60 s+) and at the first kill
- post-plant: rounds won after planting
- opening duels: the round's first kill; won when one of the team's attackers got it. The spot is where
  the team's player stood (the killer if they won it, the victim if they lost it)
Every rate is compared with every other team attacking the same map in the same circuit.
"""
from collections import Counter, defaultdict

from app.common import strength, team_rounds_sql, wilson

PACE = [("fast", 0, 30), ("mid", 30, 60), ("late", 60, 1000)]


def _rate(k, n, base):
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": k / n if n else None, "ci": [lo, hi], "league": base,
            "strength": strength(k, n, base) if n and base is not None else "weak"}


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def _pace(t):
    for name, lo, hi in PACE:
        if t is not None and lo <= t < hi:
            return name
    return None


def attack(q, team_id, map_name, round_types=None, since=None, roster=None):
    tr_sql, tr_params = team_rounds_sql(round_types, since, roster, "attack")
    base = [team_id, map_name] + tr_params
    rounds = q(tr_sql, base)
    n = len(rounds)
    if not n:
        return {"rounds": 0}
    circuit = Counter(r["circuit"] for r in rounds).most_common(1)[0][0]
    won = {(r["game_id"], r["round"]) for r in rounds if r["winner_team"] == team_id}

    plants = q(f"""
        with tr as ({tr_sql})
        select p.game_id, p.round, p.player, p.x, p.y, p.t_rel, p.site, coalesce(p.zone, '(outside zones)') as zone
        from plants p join tr on tr.game_id = p.game_id and tr.round = p.round
        where p.team_id = ?
    """, base + [team_id])
    plant_by_round = {(p["game_id"], p["round"]): p for p in plants}  # one plant per round

    openings = q(f"""
        with tr as ({tr_sql})
        select k.game_id, k.round, k.team_id, k.player, k.victim, k.victim_team, k.t_rel,
               k.x, k.y, k.vx, k.vy, k.zone, k.victim_zone, k.character
        from kills k join tr on tr.game_id = k.game_id and tr.round = k.round
        where k.first_kill
    """, base)

    # ---- league: every other team attacking this map in the same circuit
    lg_rounds = q("""select count(*) as n, count(*) filter (where winner_team = attacker_team) as won
                     from rounds where map = ? and circuit = ? and attacker_team <> ?""",
                  [map_name, circuit, team_id])[0]
    lg_plants = q("""
        select p.site, p.t_rel, (r.winner_team = r.attacker_team) as won
        from plants p join rounds r on r.game_id = p.game_id and r.round = p.round and r.attacker_team = p.team_id
        where r.map = ? and r.circuit = ? and p.team_id <> ?
    """, [map_name, circuit, team_id])
    lg_open = q("""
        select (k.team_id = r.attacker_team) as won, k.t_rel
        from kills k join rounds r on r.game_id = k.game_id and r.round = k.round
        where k.first_kill and r.map = ? and r.circuit = ? and r.attacker_team <> ?
    """, [map_name, circuit, team_id])

    # ---- sites
    sites = sorted({p["site"] for p in plants if p["site"]} | {p["site"] for p in lg_plants if p["site"]})
    lg_site = Counter(p["site"] for p in lg_plants if p["site"])
    lg_planted = sum(lg_site.values())
    team_site = Counter(p["site"] for p in plants if p["site"])
    planted = sum(team_site.values())
    site_rows = []
    for s in sites:
        s_rounds = [k for k, p in plant_by_round.items() if p["site"] == s]
        site_rows.append({
            "site": s,
            "share": _rate(team_site[s], planted, lg_site[s] / lg_planted if lg_planted else None),
            "won_after_plant": _rate(sum(1 for k in s_rounds if k in won), len(s_rounds), None),
            "median_t": _median(plant_by_round[k]["t_rel"] for k in s_rounds),
        })

    # ---- pace
    lg_pace = Counter(_pace(p["t_rel"]) for p in lg_plants)
    team_pace = Counter(_pace(p["t_rel"]) for p in plants)
    pace_rows = [{"pace": name, "label": label,
                  "share": _rate(team_pace[name], len(plants), lg_pace[name] / len(lg_plants) if lg_plants else None)}
                 for (name, _, _), label in zip(PACE, ["Under 30 s", "30–60 s", "Over 60 s"])]

    # ---- post-plant and plant rate
    planted_keys = set(plant_by_round)
    lg_post = sum(1 for p in lg_plants if p["won"]) / len(lg_plants) if lg_plants else None
    lg_plant_rate = len(lg_plants) / lg_rounds["n"] if lg_rounds["n"] else None

    # ---- opening duels
    by_zone = defaultdict(lambda: {"n": 0, "won": 0})
    by_player = defaultdict(lambda: {"n": 0, "won": 0, "agents": Counter()})
    points = []
    won_open = 0
    for o in openings:
        ours = o["team_id"] == team_id
        won_open += ours
        zone = (o["zone"] if ours else o["victim_zone"]) or "(outside zones)"
        player = o["player"] if ours else o["victim"]
        by_zone[zone]["n"] += 1
        by_zone[zone]["won"] += ours
        by_player[player]["n"] += 1
        by_player[player]["won"] += ours
        if ours:
            by_player[player]["agents"][o["character"]] += 1
        x, y = (o["x"], o["y"]) if ours else (o["vx"], o["vy"])
        if x is not None:
            points.append([round(x), round(y), bool(ours), round(o["t_rel"]) if o["t_rel"] is not None else None])
    lg_open_rate = sum(1 for o in lg_open if o["won"]) / len(lg_open) if lg_open else None
    zone_rows = sorted(({"zone": z, **_rate(v["won"], v["n"], lg_open_rate)} for z, v in by_zone.items()),
                       key=lambda r: -r["n"])
    player_rows = sorted(({"player": p, "agent": (v["agents"].most_common(1)[0][0] if v["agents"] else None),
                           **_rate(v["won"], v["n"], lg_open_rate)} for p, v in by_player.items()),
                         key=lambda r: -r["n"])

    return {
        "rounds": n, "maps": len({r["game_id"] for r in rounds}), "circuit": circuit,
        "round_win": _rate(len(won), n, lg_rounds["won"] / lg_rounds["n"] if lg_rounds["n"] else None),
        "plant_rate": _rate(len(planted_keys), n, lg_plant_rate),
        "post_plant": _rate(len(planted_keys & won), len(planted_keys), lg_post),
        "sites": site_rows,
        "pace": pace_rows,
        "plant_median_t": _median(p["t_rel"] for p in plants),
        "league_plant_median_t": _median(p["t_rel"] for p in lg_plants),
        "openings": {"won": _rate(won_open, len(openings), lg_open_rate),
                     "median_t": _median(o["t_rel"] for o in openings),
                     "league_median_t": _median(o["t_rel"] for o in lg_open),
                     "zones": zone_rows[:10], "players": player_rows},
        "points": {"plants": [[round(p["x"]), round(p["y"]), p["site"],
                               round(p["t_rel"]) if p["t_rel"] is not None else None]
                              for p in plants if p["x"] is not None],
                   "openings": points},
    }
