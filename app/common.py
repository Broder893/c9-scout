"""Shared rules for every map tab: confidence intervals, pattern strength, round filters."""
import math

ROUND_TYPES = ("pistol", "eco", "force", "full")
SIDE_COLUMNS = {"defense": ("defender_team", "def_type"), "attack": ("attacker_team", "atk_type")}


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


def team_rounds_sql(round_types, since, roster, side="defense"):
    """SQL (and params) selecting the team's rounds on one side of a map, after filters.

    Expects params team_id, map first.
    """
    team_col, type_col = SIDE_COLUMNS[side]
    sql = f"select r.game_id, r.round, r.circuit, r.winner_team from rounds r where r.{team_col} = ? and r.map = ?"
    params = []
    if round_types:
        sql += f" and r.{type_col} in {_in(round_types)}"
        params += list(round_types)
    if since:
        sql += " and r.date >= ?"
        params.append(since)
    if roster:
        sql += f""" and (select count(*) from loadouts l where l.game_id = r.game_id and l.round = r.round
                        and l.team_id = r.{team_col} and l.player_id in {_in(roster)}) >= 4"""
        params += list(roster)
    return sql, params


