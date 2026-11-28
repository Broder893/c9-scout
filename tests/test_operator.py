from app.common import wilson
from app.operator import BUCKET_LABELS, operator, side_report


def test_operator_returns_empty_reports_for_both_sides():
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        return []

    result = operator(q, 7, "Ascent")

    assert result == {"defense": {"rounds": 0}, "attack": {"rounds": 0}}
    assert len(calls) == 2
    assert "r.defender_team = ?" in calls[0][0]
    assert "r.attacker_team = ?" in calls[1][0]
    assert calls[0][1] == [7, "Ascent"]
    assert calls[1][1] == [7, "Ascent"]


def test_side_report_aggregates_operator_holders_kills_and_timing_buckets():
    rounds = [
        {"game_id": "g1", "round": 1, "circuit": "VCT"},
        {"game_id": "g1", "round": 2, "circuit": "VCT"},
        {"game_id": "g2", "round": 1, "circuit": "VCT"},
    ]
    holders = [
        {"game_id": "g1", "round": 1, "player_id": 1, "player": "Alice", "character": "jett"},
        {"game_id": "g1", "round": 1, "player_id": 2, "player": "Bob", "character": "chamber"},
        {"game_id": "g1", "round": 2, "player_id": 1, "player": "Alice", "character": "jett"},
        {"game_id": "g2", "round": 1, "player_id": 2, "player": "Bob", "character": "chamber"},
    ]
    times = [0, 10, 20, 30, 45, 60, None]
    zones = ["A", "A", "B", "C", "D", "E", None]
    styles = ["aggressive", "passive", "aggressive", "aggressive", "passive", "aggressive", None]
    kills = [
        {"game_id": "g1" if i < 5 else "g2", "round": 1 if i in (0, 1, 2, 5, 6) else 2,
         "player": "Alice" if i < 5 else "Bob", "x": 10 + i * 10, "y": 20 + i * 10,
         "vx": 30 + i * 10, "vy": 40 + i * 10, "t_rel": t, "first_kill": i in (0, 2, 4),
         "zone": zone or "(outside zones)", "op_style": style}
        for i, (t, zone, style) in enumerate(zip(times, zones, styles))
    ]
    deaths = [
        {"game_id": "g1", "round": 1, "victim_id": 1, "victim": "Alice", "vx": 90, "vy": 91,
         "t_rel": 12, "zone": "A"},
        # A death in the same round is ignored because this player never held the Operator.
        {"game_id": "g1", "round": 1, "victim_id": 99, "victim": "Other", "vx": 92, "vy": 93,
         "t_rel": 14, "zone": "Other"},
        {"game_id": "g1", "round": 2, "victim_id": 1, "victim": "Alice", "vx": 80, "vy": 81,
         "t_rel": 22, "zone": "B"},
        {"game_id": "g2", "round": 1, "victim_id": 2, "victim": "Bob", "vx": None, "vy": None,
         "t_rel": 65, "zone": "E"},
    ]
    league_rounds = {"rounds": 10, "op_rounds": 4}
    league_kills = [
        {"t_rel": 9, "first_kill": True, "op_style": "aggressive"},
        {"t_rel": 10, "first_kill": False, "op_style": "passive"},
        {"t_rel": None, "first_kill": False, "op_style": None},
    ]
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        if sql.startswith("select r.game_id"):
            return rounds
        if "where l.team_id = ? and l.primary_weapon = 'operator'" in sql:
            return holders
        if "where k.team_id = ? and k.weapon = 'operator'" in sql:
            return kills
        if "where k.victim_team = ?" in sql:
            return deaths
        if "as lost" in sql:
            return [{"lost": 2}]
        if "select count(*) as rounds" in sql:
            return [league_rounds]
        if "select k.t_rel, k.first_kill" in sql:
            return league_kills
        raise AssertionError(f"Unexpected query: {sql}")

    result = side_report(
        q,
        7,
        "Ascent",
        "defense",
        round_types=["full"],
        since="2025-01-01",
        roster=["p1"],
    )

    assert result["rounds"] == 3
    assert result["maps"] == 2
    assert result["circuit"] == "VCT"
    assert result["op_rounds"] == {
        "k": 3, "n": 3, "rate": 1.0, "ci": list(wilson(3, 3)), "league": 0.4, "strength": "weak"
    }
    assert result["holders"] == [
        {"player": "Alice", "rounds": 2, "agent": "jett"},
        {"player": "Bob", "rounds": 2, "agent": "chamber"},
    ]
    assert result["shifts"] == {"maps_with_op": 2, "maps_shared": 1}
    assert result["kills"] == {
        "total": 7,
        "rounds_with_kill": 3,
        "median_t": 30,
        "league_median_t": 10,
        "first": {"k": 3, "n": 7, "rate": 3 / 7, "ci": list(wilson(3, 7)),
                  "league": 1 / 3, "strength": "weak"},
        "aggressive": {"k": 4, "n": 6, "rate": 4 / 6, "ci": list(wilson(4, 6)),
                       "league": 0.5, "strength": "weak"},
    }
    assert result["lost"] == {
        "k": 3, "n": 3, "rate": 1.0, "ci": list(wilson(3, 3)), "league": 0.5, "strength": "weak"
    }
    assert result["zones"] == [
        {"zone": "A", "kills": 2, "first_kills": 1, "median_t": 10, "style": "passive"},
        {"zone": "B", "kills": 1, "first_kills": 1, "median_t": 20, "style": "aggressive"},
        {"zone": "C", "kills": 1, "first_kills": 0, "median_t": 30, "style": "aggressive"},
        {"zone": "D", "kills": 1, "first_kills": 1, "median_t": 45, "style": "passive"},
        {"zone": "E", "kills": 1, "first_kills": 0, "median_t": 60, "style": "aggressive"},
        {"zone": "(outside zones)", "kills": 1, "first_kills": 0, "median_t": None, "style": None},
    ]
    assert result["death_zones"] == [
        {"zone": "A", "deaths": 1},
        {"zone": "B", "deaths": 1},
        {"zone": "E", "deaths": 1},
    ]
    assert result["timing"] == [
        {"label": BUCKET_LABELS[i], "team": 1 / 7, "league": (1 / 3 if i < 2 else 0), "team_kills": 1}
        for i in range(6)
    ]
    assert result["points"] == {
        "kills": [[10 + i * 10, 20 + i * 10, 30 + i * 10, 40 + i * 10, t, i in (0, 2, 4)]
                  for i, t in enumerate(times)],
        "deaths": [[90, 91, 12], [80, 81, 22]],
    }

    assert len(calls) == 7
    assert "r.defender_team = ?" in calls[0][0]
    assert "r.def_type in (?)" in calls[0][0]
    assert calls[0][1] == [7, "Ascent", "full", "2025-01-01", "p1"]
    assert calls[1][1] == [7, "Ascent", "full", "2025-01-01", "p1", 7]
    assert calls[2][1] == [7, "Ascent", "full", "2025-01-01", "p1", 7]
    assert calls[3][1] == [7, "Ascent", "full", "2025-01-01", "p1", 7]
    assert calls[4][1] == ["Ascent", "VCT", 7]
    assert calls[5][1] == ["Ascent", "VCT", 7]
    assert calls[6][1] == ["Ascent", "VCT", 7]


def test_side_report_attack_omits_defense_style_metrics():
    rounds = [{"game_id": "g1", "round": 1, "circuit": "VCT"}]
    holders = [{"game_id": "g1", "round": 1, "player_id": 3, "player": "Dana", "character": "jett"}]
    kills = [{"game_id": "g1", "round": 1, "player": "Dana", "x": 10, "y": 20,
              "vx": 30, "vy": 40, "t_rel": 15, "first_kill": True, "zone": "A",
              "op_style": "aggressive"}]
    league_kills = [
        {"t_rel": 10, "first_kill": True, "op_style": "aggressive"},
        {"t_rel": 20, "first_kill": False, "op_style": "passive"},
    ]

    def q(sql, params):
        if sql.startswith("select r.game_id"):
            return rounds
        if "where l.team_id = ? and l.primary_weapon = 'operator'" in sql:
            return holders
        if "where k.team_id = ? and k.weapon = 'operator'" in sql:
            return kills
        if "where k.victim_team = ?" in sql:
            return []
        if "as lost" in sql:
            return [{"lost": 1}]
        if "select count(*) as rounds" in sql:
            assert "atk_ops" in sql
            return [{"rounds": 5, "op_rounds": 2}]
        if "select k.t_rel, k.first_kill" in sql:
            return league_kills
        raise AssertionError(f"Unexpected query: {sql}")

    result = side_report(q, 7, "Ascent", "attack")

    assert result["rounds"] == 1
    assert result["op_rounds"]["league"] == 0.4
    assert result["kills"]["aggressive"] is None
    assert result["zones"] == [
        {"zone": "A", "kills": 1, "first_kills": 1, "median_t": 15, "style": None}
    ]
    assert result["timing"][1] == {"label": BUCKET_LABELS[1], "team": 1.0, "league": 0.5, "team_kills": 1}
    assert result["lost"]["k"] == 0
    assert result["lost"]["league"] == 0.5