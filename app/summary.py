"""Summary tab: the few patterns that set a team apart on one map, and what to do about them.

1. Every rate from the Defense, Attack and Operator tabs becomes a candidate (with its league rate).
2. A candidate counts as a tendency only if it has at least MIN_ROUNDS rounds and the league rate falls
   outside the team's 95% Wilson interval. Tendencies are ranked by how many standard errors the team sits
   from the league (|z|), so a big gap on a large sample comes first.
3. Anti-strat rules (rules/antistrat.yaml, written by a person) turn tendencies into advice.
"""
import math
import os

import yaml

from app.attack import attack
from app.defense import defense
from app.operator import operator

MIN_ROUNDS = 10
MIN_COUNT = 5        # the event (or, for "below", the expected league count) must reach 5 rounds
MIN_GAP = 0.08       # at least 8 percentage points from the league
PER_METRIC = 2       # at most two tendencies of the same kind in the top list
TOP = 5
RULES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "antistrat.yaml")


def _pct(v):
    return f"{round(v * 100)}%"


def _cand(metric, tab, r, text, **facts):
    """A candidate from a rate dict with k, n, rate, ci, league."""
    k, n, rate, league = r["k"], r["n"], r["rate"], r["league"]
    if not n or rate is None or league is None:
        return None
    differs = not (r["ci"][0] <= league <= r["ci"][1])
    p0 = min(max(league, 0.05), 0.95)  # keep near-zero league rates from inflating z
    se = math.sqrt(p0 * (1 - p0) / n)
    return {"metric": metric, "tab": tab, "k": k, "n": n, "rate": rate, "league": league, "ci": r["ci"],
            "direction": "above" if rate > league else "below", "differs": differs,
            "z": (rate - league) / se, "text": text, "facts": facts}


def candidates(d, a, o):
    out = []
    if d.get("rounds"):
        for row in d["rows"]:
            if row["league_rate"] is None or row["zone"].endswith("Spawn"):
                continue  # spawn = utility thrown from spawn during the buy phase: the landing spot is elsewhere
            r = {"k": row["rounds"], "n": row["of"], "rate": row["rate"], "ci": row["ci"], "league": row["league_rate"]}
            more = row["rate"] > row["league_rate"]
            thrown = row.get("thrown", False)
            where = f"thrown from {row['zone']}" if thrown else f"in {row['zone']}"
            verb, rarely = ("throw", "rarely throw") if thrown else ("put", "rarely put")
            prep = "from" if thrown else "in"
            text = (f"They {verb} {row['utility']} {prep} {row['zone']} in {_pct(row['rate'])} of defense rounds"
                    if more else
                    f"They {rarely} {row['utility']} {prep} {row['zone']}: {_pct(row['rate'])} of defense rounds")
            out.append(_cand("defense.setup", "defense", r, text, utility=row["utility"], zone=row["zone"],
                             where=where, thrown="yes" if thrown else "no",
                             players=", ".join(row["players"]), side="defense"))
    if a.get("rounds"):
        out.append(_cand("attack.round_win", "attack", a["round_win"],
                         f"They win {_pct(a['round_win']['rate'] or 0)} of attack rounds", side="attack"))
        out.append(_cand("attack.plant_rate", "attack", a["plant_rate"],
                         f"They get the spike down in {_pct(a['plant_rate']['rate'] or 0)} of attack rounds", side="attack"))
        out.append(_cand("attack.post_plant", "attack", a["post_plant"],
                         f"Once the spike is down they win {_pct(a['post_plant']['rate'] or 0)} of rounds", side="attack"))
        for s in a["sites"]:
            out.append(_cand("attack.site", "attack", s["share"],
                             f"{_pct(s['share']['rate'] or 0)} of their plants go to {s['site']}", site=s["site"], side="attack"))
        windows = {"fast": "in the first 30 s", "mid": "between 30 and 60 s", "late": "after 60 s"}
        for p in a["pace"]:
            out.append(_cand("attack.pace", "attack", p["share"],
                             f"{_pct(p['share']['rate'] or 0)} of their plants come {windows[p['pace']]}",
                             pace=p["pace"], window=windows[p["pace"]], side="attack"))
        ow = a["openings"]["won"]
        out.append(_cand("attack.openings", "attack", ow,
                         f"They win {_pct(ow['rate'] or 0)} of opening duels on attack", side="attack"))
        for z in a["openings"]["zones"]:
            out.append(_cand("attack.opening_zone", "attack", z,
                             f"Their opening duels in {z['zone']}: {z['k']} won of {z['n']}", zone=z["zone"], side="attack"))
        for p in a["openings"]["players"]:
            agent = f" ({p['agent'].upper() if p['agent'] == 'kay/o' else (p['agent'] or '').capitalize()})" if p["agent"] else ""
            out.append(_cand("attack.opening_player", "attack", p,
                             f"{p['player']}{agent} takes {p['n']} opening duels and wins {_pct(p['rate'] or 0)}",
                             player=p["player"], side="attack"))
    for side in ("defense", "attack"):
        s = o.get(side) or {}
        if not s.get("rounds"):
            continue
        out.append(_cand("op.rounds", "operator", s["op_rounds"],
                         f"They hold an Operator in {_pct(s['op_rounds']['rate'] or 0)} of {side} rounds", side=side))
        out.append(_cand("op.first", "operator", s["kills"]["first"],
                         f"{_pct(s['kills']['first']['rate'] or 0)} of their Op kills on {side} open the round", side=side))
        if s["kills"].get("aggressive"):
            out.append(_cand("op.aggressive", "operator", s["kills"]["aggressive"],
                             f"{_pct(s['kills']['aggressive']['rate'] or 0)} of their Op kills on defense come from aggressive angles",
                             side=side))
        deaths = ", ".join(z["zone"] for z in s["death_zones"][:2])
        out.append(_cand("op.lost", "operator", s["lost"],
                         f"Their Op holder dies in {_pct(s['lost']['rate'] or 0)} of {side} Op rounds", side=side,
                         death_zones=deaths or "no zone in particular",
                         holder=s["holders"][0]["player"] if s["holders"] else "their sniper"))
    return [c for c in out if c]


def is_tendency(c):
    """Clearly different from the league, on enough rounds, by a gap a coach would care about."""
    if not c["differs"] or c["n"] < MIN_ROUNDS or abs(c["rate"] - c["league"]) < MIN_GAP:
        return False
    if c["direction"] == "above":
        return c["k"] >= MIN_COUNT
    return c["league"] * c["n"] >= MIN_COUNT


def load_rules(path=RULES_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or []


def apply_rules(tendencies, rules, per_rule=2):
    advice, used = [], {}
    for c in tendencies:
        for rule in rules:
            if rule.get("metric") != c["metric"]:
                continue
            if rule.get("direction") and rule["direction"] != c["direction"]:
                continue
            if c["n"] < rule.get("min_rounds", MIN_ROUNDS):
                continue
            if "min_rate" in rule and c["rate"] < rule["min_rate"]:
                continue
            if "max_rate" in rule and c["rate"] > rule["max_rate"]:
                continue
            if any(c["facts"].get(key) != value for key, value in (rule.get("only") or {}).items()):
                continue
            if used.get(rule["id"], 0) >= per_rule:
                break  # this rule already spoke twice: leave room for other kinds of advice
            fields = {**c["facts"], "pct": _pct(c["rate"]), "league": _pct(c["league"]), "k": c["k"], "n": c["n"]}
            try:
                text = rule["advice"].format(**fields)
            except (KeyError, IndexError):
                continue
            advice.append({"rule": rule["id"], "reviewed": bool(rule.get("reviewed")), "advice": text, "because": c})
            used[rule["id"]] = used.get(rule["id"], 0) + 1
            break  # one piece of advice per tendency: the first matching rule wins
    return advice


def summary(q, team_id, map_name, round_types=None, since=None, roster=None, rules=None):
    d = defense(q, team_id, map_name, round_types, since, roster)
    a = attack(q, team_id, map_name, round_types, since, roster)
    o = operator(q, team_id, map_name, round_types, since, roster)
    cands = candidates(d, a, o)
    tendencies = sorted((c for c in cands if is_tendency(c)), key=lambda c: -abs(c["z"]))
    top, per = [], {}
    for c in tendencies:
        if per.get(c["metric"], 0) < PER_METRIC:
            top.append(c)
            per[c["metric"]] = per.get(c["metric"], 0) + 1
    rules = load_rules() if rules is None else rules
    return {
        "rounds": (d.get("rounds") or 0) + (a.get("rounds") or 0),
        "defense_rounds": d.get("rounds") or 0, "attack_rounds": a.get("rounds") or 0,
        "maps": max(d.get("maps") or 0, a.get("maps") or 0),
        "circuit": d.get("circuit") or a.get("circuit"),
        "checked": len(cands),
        "tendencies": top[:TOP],
        "more": [c for c in tendencies if c not in top[:TOP]][:10],
        "antistrat": apply_rules(tendencies, rules)[:TOP],
    }
