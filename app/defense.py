"""Defense tab: where a team sets up Sentinel utility on one map, compared with the league.

Definitions (also in the README):
- setup utility: one of SETUP below, used before SETUP_WINDOW s into the round (buy phase included)
- a team's rate for "utility U in zone Z" = defense rounds with U placed in Z / defense rounds in which
  the team played U's agent (so a Vyse habit is not diluted by maps where they had no Vyse)
- league rate: the same, over every other team's defense rounds on that map in the same circuit
- strength: strong = 30+ rounds and the league rate falls outside the team's 95% Wilson interval;
  medium = 10+ rounds and either different from the league or 30+ rounds; weak otherwise
"""
import math
from collections import Counter

SETUP_WINDOW = 5
SETUP = {  # ability id -> (agent, label)
    "trapwire": ("cypher", "Cypher trapwire"), "spycam": ("cypher", "Cypher camera"),
    "cyber-cage": ("cypher", "Cypher cage"),
    "alarmbot": ("killjoy", "Killjoy alarmbot"), "turret": ("killjoy", "Killjoy turret"),
    "nanoswarm": ("killjoy", "Killjoy nanoswarm"),
    "trademark": ("chamber", "Chamber trip"), "rendezvous": ("chamber", "Chamber teleport"),
    "razorvine": ("vyse", "Vyse razorvine"), "shear": ("vyse", "Vyse shear"), "arc-rose": ("vyse", "Vyse arc rose"),
    "gravnet": ("deadlock", "Deadlock gravnet"), "sonic-sensor": ("deadlock", "Deadlock sensor"),
    "barrier-mesh": ("deadlock", "Deadlock barrier"),
    "chokehold": ("veto", "Veto chokehold"), "interceptor": ("veto", "Veto interceptor"),
    "crosscut": ("veto", "Veto crosscut"),
    "barrier-orb": ("sage", "Sage wall"),
}
ROUND_TYPES = ("pistol", "eco", "force", "full")
SIGNATURE_MIN_SHARE = 0.15  # an item must appear in 15% of rounds to define a recurring setup


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def strength(k, n, base):
    lo, hi = wilson(k, n)
    differs = base is not None and not (lo <= base <= hi)
    if n >= 30 and differs:
        return "strong"
    if n >= 10 and (differs or n >= 30):
        return "medium"
    return "weak"


def _in(values):
    return "(" + ",".join("?" for _ in values) + ")"


def team_rounds_sql(round_types, since, roster):
    """SQL (and params) selecting the team's defense rounds on a map, after filters.

    Expects params team_id, map first.
    """
    sql = "select r.game_id, r.round, r.circuit from rounds r where r.defender_team = ? and r.map = ?"
    params = []
    if round_types:
        sql += f" and r.def_type in {_in(round_types)}"
        params += list(round_types)
    if since:
        sql += " and r.date >= ?"
        params.append(since)
    if roster:
        sql += f""" and (select count(*) from loadouts l where l.game_id = r.game_id and l.round = r.round
                        and l.team_id = r.defender_team and l.player_id in {_in(roster)}) >= 4"""
        params += list(roster)
    return sql, params


def defense(q, team_id, map_name, round_types=None, since=None, roster=None):
    """q(sql, params) -> list of dicts. Returns everything the Defense tab draws."""
    abilities = list(SETUP)
    tr_sql, tr_params = team_rounds_sql(round_types, since, roster)
    base_params = [team_id, map_name] + tr_params

    rounds = q(tr_sql, base_params)
    n_rounds = len(rounds)
    circuit = Counter(r["circuit"] for r in rounds).most_common(1)[0][0] if rounds else None
    if not n_rounds:
        return {"rounds": 0, "maps": 0, "rows": [], "points": [], "setups": [], "agents": []}

    # rounds in which the team had each agent
    agents = q(f"""
        with tr as ({tr_sql})
        select l.character as agent, count(distinct l.game_id || '-' || l.round) as rounds,
               count(distinct l.game_id) as maps, string_agg(distinct l.player, ', ') as players
        from loadouts l join tr on tr.game_id = l.game_id and tr.round = l.round
        where l.team_id = ? group by l.character order by rounds desc
    """, base_params + [team_id])
    agent_rounds = {a["agent"]: a["rounds"] for a in agents}

    # the team's setup casts
    casts = q(f"""
        with tr as ({tr_sql})
        select c.game_id, c.round, c.ability, coalesce(c.zone, '(outside zones)') as zone,
               c.px, c.py, c.player, c.t_rel
        from casts c join tr on tr.game_id = c.game_id and tr.round = c.round
        where c.team_id = ? and c.side = 'defender' and c.ability in {_in(abilities)}
          and (c.t_rel is null or c.t_rel <= {SETUP_WINDOW})
    """, base_params + [team_id] + abilities)

    # league baseline on the same map and circuit, every other team, all dates
    league_agents = {r["agent"]: r["rounds"] for r in q(f"""
        select l.character as agent, count(distinct l.game_id || '-' || l.round || '-' || l.team_id) as rounds
        from loadouts l join rounds r on r.game_id = l.game_id and r.round = l.round and r.defender_team = l.team_id
        where r.map = ? and r.circuit = ? and l.team_id <> ? group by l.character
    """, [map_name, circuit, team_id])}
    league = {(r["zone"], r["ability"]): r["rounds"] for r in q(f"""
        select c.zone, c.ability, count(distinct c.game_id || '-' || c.round || '-' || c.team_id) as rounds
        from casts c join rounds r on r.game_id = c.game_id and r.round = c.round and r.defender_team = c.team_id
        where r.map = ? and r.circuit = ? and c.team_id <> ? and c.ability in {_in(abilities)}
          and (c.t_rel is null or c.t_rel <= {SETUP_WINDOW}) and c.zone is not null
        group by all
    """, [map_name, circuit, team_id] + abilities)}

    # rows: one per (zone, utility)
    groups = {}
    for c in casts:
        g = groups.setdefault((c["zone"], c["ability"]), {"rounds": set(), "players": Counter(), "t": []})
        g["rounds"].add((c["game_id"], c["round"]))
        g["players"][c["player"]] += 1
        if c["t_rel"] is not None:
            g["t"].append(c["t_rel"])
    rows = []
    for (zone, ab), g in groups.items():
        agent, label = SETUP[ab]
        n = agent_rounds.get(agent, 0)
        k = len(g["rounds"])
        if not n:
            continue
        ln, lk = league_agents.get(agent, 0), league.get((zone, ab), 0)
        base = lk / ln if ln and zone != "(outside zones)" else None
        lo, hi = wilson(k, n)
        rows.append(dict(zone=zone, ability=ab, utility=label, agent=agent, rounds=k, of=n, rate=k / n,
                         ci=[lo, hi], league_rate=base, league_rounds=ln,
                         strength=strength(k, n, base) if base is not None else "weak",
                         players=[p for p, _ in g["players"].most_common(2)],
                         median_t=sorted(g["t"])[len(g["t"]) // 2] if g["t"] else None))
    rows.sort(key=lambda r: (-r["rounds"], r["zone"]))

    # recurring setups: the combination of frequent items placed in each round
    per_round = {}
    for c in casts:
        per_round.setdefault((c["game_id"], c["round"]), set()).add((c["ability"], c["zone"]))
    item_freq = Counter(i for items in per_round.values() for i in items)
    frequent = {i for i, k in item_freq.items() if k / n_rounds >= SIGNATURE_MIN_SHARE and i[1] != "(outside zones)"}
    sigs = Counter()
    for r in rounds:
        items = per_round.get((r["game_id"], r["round"]), set()) & frequent
        sigs[tuple(sorted(items, key=lambda i: (SETUP[i[0]][0], i[1], i[0])))] += 1
    setups = [dict(items=[{"utility": SETUP[a][1], "ability": a, "zone": z} for a, z in sig],
                   rounds=k, rate=k / n_rounds)
              for sig, k in sigs.most_common(5) if sig][:4]

    points = [[round(c["px"]), round(c["py"]), c["ability"], c["zone"]] for c in casts if c["px"] is not None]
    return {"rounds": n_rounds, "maps": len({r["game_id"] for r in rounds}), "circuit": circuit,
            "agents": agents, "rows": rows, "setups": setups, "points": points,
            "definitions": {"setup_window_s": SETUP_WINDOW, "signature_min_share": SIGNATURE_MIN_SHARE}}
