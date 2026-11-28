from app.attack import attack
from app.common import wilson


def test_attack_returns_empty_result_without_rounds():
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        return []

    result = attack(q, 7, "Ascent", round_types=["full"], since="2025-01-01", roster=["p1"])

    assert result == {"rounds": 0}
    assert len(calls) == 1
    assert calls[0][1] == [7, "Ascent", "full", "2025-01-01", "p1"]


def test_attack_aggregates_sites_pace_and_opening_duels():
    rounds = [
        {"game_id": "g1", "round": 1, "circuit": "VCT", "winner_team": 7},
        {"game_id": "g1", "round": 2, "circuit": "VCT", "winner_team": 8},
        {"game_id": "g2", "round": 1, "circuit": "VCT", "winner_team": 7},
        {"game_id": "g2", "round": 2, "circuit": "VCT", "winner_team": 8},
    ]
    plants = [
        {"game_id": "g1", "round": 1, "player": "Alice", "x": 10.4, "y": 20.6,
         "t_rel": 29, "site": "A", "zone": "A Main"},
        {"game_id": "g1", "round": 2, "player": "Bob", "x": 30.0, "y": 40.0,
         "t_rel": 30, "site": "B", "zone": "B Site"},
        {"game_id": "g2", "round": 1, "player": "Alice", "x": 50.0, "y": 60.0,
         "t_rel": 60, "site": "A", "zone": "A Site"},
    ]
    openings = [
        {"game_id": "g1", "round": 1, "team_id": 7, "player": "Alice", "victim": "EnemyOne",
         "victim_team": 8, "t_rel": 5, "x": 14.4, "y": 15.2, "vx": 90.0, "vy": 91.0,
         "zone": "A Main", "victim_zone": "C Site", "character": "jett"},
        {"game_id": "g1", "round": 2, "team_id": 8, "player": "EnemyTwo", "victim": "Alice",
         "victim_team": 7, "t_rel": 20, "x": 80.0, "y": 81.0, "vx": 25.2, "vy": 35.4,
         "zone": "B Site", "victim_zone": "A Main", "character": "raze"},
        {"game_id": "g2", "round": 1, "team_id": 7, "player": "Bob", "victim": "EnemyThree",
         "victim_team": 8, "t_rel": None, "x": None, "y": None, "vx": 70.0, "vy": 71.0,
         "zone": None, "victim_zone": "A Site", "character": "jett"},
        {"game_id": "g2", "round": 2, "team_id": 8, "player": "EnemyFour", "victim": "Bob",
         "victim_team": 7, "t_rel": 30, "x": 55.0, "y": 56.0, "vx": 45.4, "vy": 50.6,
         "zone": "A Site", "victim_zone": None, "character": "omen"},
    ]
    league_rounds = {"n": 8, "won": 5}
    league_plants = [
        {"site": "A", "t_rel": 10, "won": True},
        {"site": "A", "t_rel": 40, "won": True},
        {"site": "B", "t_rel": 70, "won": False},
        {"site": "B", "t_rel": None, "won": True},
    ]
    league_openings = [
        {"won": True, "t_rel": 8},
        {"won": False, "t_rel": 22},
        {"won": True, "t_rel": None},
        {"won": False, "t_rel": 35},
    ]
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        if sql.startswith("select r.game_id"):
            return rounds
        if "from plants p join tr" in sql:
            return plants
        if "from kills k join tr" in sql:
            return openings
        if "select count(*) as n" in sql:
            return [league_rounds]
        if "from plants p join rounds" in sql:
            return league_plants
        if "select (k.team_id = r.attacker_team)" in sql:
            return league_openings
        raise AssertionError(f"Unexpected query: {sql}")

    result = attack(
        q,
        7,
        "Ascent",
        round_types=["full"],
        since="2025-01-01",
        roster=["p1"],
    )

    assert result["rounds"] == 4
    assert result["maps"] == 2
    assert result["circuit"] == "VCT"
    assert result["round_win"] == {
        "k": 2, "n": 4, "rate": 0.5, "ci": list(wilson(2, 4)), "league": 5 / 8, "strength": "weak"
    }
    assert result["plant_rate"]["k"] == 3
    assert result["plant_rate"]["n"] == 4
    assert result["plant_rate"]["league"] == 0.5
    assert result["post_plant"]["k"] == 2
    assert result["post_plant"]["n"] == 3
    assert result["post_plant"]["league"] == 0.75

    assert result["sites"] == [
        {
            "site": "A",
            "share": {"k": 2, "n": 3, "rate": 2 / 3, "ci": list(wilson(2, 3)),
                      "league": 0.5, "strength": "weak"},
            "won_after_plant": {"k": 2, "n": 2, "rate": 1.0, "ci": list(wilson(2, 2)),
                                "league": None, "strength": "weak"},
            "median_t": 60,
        },
        {
            "site": "B",
            "share": {"k": 1, "n": 3, "rate": 1 / 3, "ci": list(wilson(1, 3)),
                      "league": 0.5, "strength": "weak"},
            "won_after_plant": {"k": 0, "n": 1, "rate": 0.0, "ci": list(wilson(0, 1)),
                                "league": None, "strength": "weak"},
            "median_t": 30,
        },
    ]
    assert result["pace"] == [
        {"pace": "fast", "label": "Under 30 s",
         "share": {"k": 1, "n": 3, "rate": 1 / 3, "ci": list(wilson(1, 3)),
                   "league": 0.25, "strength": "weak"}},
        {"pace": "mid", "label": "30–60 s",
         "share": {"k": 1, "n": 3, "rate": 1 / 3, "ci": list(wilson(1, 3)),
                   "league": 0.25, "strength": "weak"}},
        {"pace": "late", "label": "Over 60 s",
         "share": {"k": 1, "n": 3, "rate": 1 / 3, "ci": list(wilson(1, 3)),
                   "league": 0.25, "strength": "weak"}},
    ]
    assert result["plant_median_t"] == 30
    assert result["league_plant_median_t"] == 40

    assert result["openings"]["won"] == {
        "k": 2, "n": 4, "rate": 0.5, "ci": list(wilson(2, 4)), "league": 0.5, "strength": "weak"
    }
    assert result["openings"]["median_t"] == 20
    assert result["openings"]["league_median_t"] == 22
    assert result["openings"]["zones"] == [
        {"zone": "A Main", "k": 1, "n": 2, "rate": 0.5, "ci": list(wilson(1, 2)),
         "league": 0.5, "strength": "weak"},
        {"zone": "(outside zones)", "k": 1, "n": 2, "rate": 0.5, "ci": list(wilson(1, 2)),
         "league": 0.5, "strength": "weak"},
    ]
    assert result["openings"]["players"] == [
        {"player": "Alice", "agent": "jett", "k": 1, "n": 2, "rate": 0.5,
         "ci": list(wilson(1, 2)), "league": 0.5, "strength": "weak"},
        {"player": "Bob", "agent": "jett", "k": 1, "n": 2, "rate": 0.5,
         "ci": list(wilson(1, 2)), "league": 0.5, "strength": "weak"},
    ]
    assert result["points"] == {
        "plants": [[10, 21, "A", 29], [30, 40, "B", 30], [50, 60, "A", 60]],
        "openings": [[14, 15, True, 5], [25, 35, False, 20], [45, 51, False, 30]],
    }

    assert len(calls) == 6
    assert calls[0][1] == [7, "Ascent", "full", "2025-01-01", "p1"]
    assert "r.attacker_team = ?" in calls[0][0]
    assert "r.atk_type in (?)" in calls[0][0]
    assert calls[1][1] == [7, "Ascent", "full", "2025-01-01", "p1", 7]
    assert calls[2][1] == [7, "Ascent", "full", "2025-01-01", "p1"]
    assert calls[3][1] == ["Ascent", "VCT", 7]
    assert calls[4][1] == ["Ascent", "VCT", 7]
    assert calls[5][1] == ["Ascent", "VCT", 7]