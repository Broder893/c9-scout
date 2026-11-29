from collections import Counter

import pytest

from app.defense import SETUP, defense, strength, wilson


def test_wilson_with_no_trials_returns_uninformative_interval():
    assert wilson(0, 0) == (0.0, 1.0)


def test_wilson_all_successes_has_upper_bound_of_one():
    lo, hi = wilson(10, 10)

    assert lo == pytest.approx(0.7224598)
    assert hi == 1.0


@pytest.mark.parametrize(
    ("k", "n", "base", "expected"),
    [
        (0, 0, None, "weak"),
        (5, 10, 0.5, "weak"),  # league rate is inside the interval
        (5, 10, 0.95, "medium"),  # league rate is outside the interval
        (15, 30, 0.5, "medium"),  # at least 30 rounds, but no difference
        (15, 30, 0.95, "strong"),
        (10, 10, 0.95, "weak"),  # all-success interval includes this baseline
    ],
)
def test_strength_uses_round_count_and_league_interval(k, n, base, expected):
    assert strength(k, n, base) == expected


def test_defense_returns_empty_result_without_rounds():
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        return []

    result = defense(q, 7, "Ascent", round_types=["full"], since="2025-01-01", roster=["p1"])

    assert result == {"rounds": 0, "maps": 0, "rows": [], "points": [], "setups": [], "agents": []}
    assert len(calls) == 1
    assert calls[0][1] == [7, "Ascent", "full", "2025-01-01", "p1"]


def test_defense_aggregates_team_casts_and_league_rates():
    rounds = [
        {"game_id": "g1", "round": 1, "circuit": "VCT"},
        {"game_id": "g1", "round": 2, "circuit": "VCT"},
        {"game_id": "g2", "round": 1, "circuit": "VCT"},
        {"game_id": "g2", "round": 2, "circuit": "VCT"},
    ]
    agents = [
        {"agent": "cypher", "rounds": 4, "maps": 2, "players": "Alice, Bob"},
        {"agent": "killjoy", "rounds": 2, "maps": 1, "players": "Carol"},
    ]
    casts = [
        {"game_id": "g1", "round": 1, "ability": "trapwire", "zone": "A", "px": 10.4, "py": 20.6,
         "player": "Alice", "t_rel": 2},
        # A second cast in the same round must not inflate the round rate or setup frequency.
        {"game_id": "g1", "round": 1, "ability": "trapwire", "zone": "A", "px": 12.2, "py": 21.8,
         "player": "Alice", "t_rel": 4},
        {"game_id": "g1", "round": 1, "ability": "spycam", "zone": "B", "px": 30.0, "py": 40.0,
         "player": "Bob", "t_rel": 3},
        {"game_id": "g1", "round": 2, "ability": "trapwire", "zone": "A", "px": 11.0, "py": 22.0,
         "player": "Bob", "t_rel": 5},
        {"game_id": "g2", "round": 1, "ability": "spycam", "zone": "B", "px": None, "py": None,
         "player": "Alice", "t_rel": None},
        {"game_id": "g2", "round": 2, "ability": "trapwire", "zone": "(outside zones)", "px": 50.0,
         "py": 60.0, "player": "Alice", "t_rel": 1},
    ]
    league_rounds = [
        {"game_id": "g3", "round": number, "team_id": 8}
        for number in range(1, 6)
    ]
    league_casts = [
        {"game_id": "g3", "round": 1, "team_id": 8, "zone": "A", "ability": "trapwire"},
        {"game_id": "g3", "round": 2, "team_id": 8, "zone": "A", "ability": "trapwire"},
        {"game_id": "g3", "round": 3, "team_id": 8, "zone": "B", "ability": "spycam"},
    ]
    calls = []

    def q(sql, params):
        calls.append((sql, params))
        if sql.startswith("select r.game_id"):
            return rounds
        if "string_agg(distinct l.player" in sql:
            return agents
        if "from casts c join tr" in sql:
            return casts
        if "select l.character as agent" in sql:
            rounds_by_agent = {"cypher": set()}
            for round_data in league_rounds:
                rounds_by_agent["cypher"].add(
                    (round_data["game_id"], round_data["round"], round_data["team_id"])
                )
            return [{"agent": agent, "rounds": len(rounds)} for agent, rounds in rounds_by_agent.items()]
        if "select c.zone, c.ability" in sql:
            counts = Counter((cast["zone"], cast["ability"]) for cast in league_casts)
            return [{"zone": zone, "ability": ability, "rounds": count}
                    for (zone, ability), count in counts.items()]
        raise AssertionError(f"Unexpected query: {sql}")

    result = defense(
        q,
        7,
        "Ascent",
        round_types=["full", "force"],
        since="2025-01-01",
        roster=["p1", "p2"],
    )

    assert result["rounds"] == 4
    assert result["maps"] == 2
    assert result["circuit"] == "VCT"
    assert result["agents"] == agents
    assert result["definitions"] == {"setup_window_s": 5, "signature_min_share": 0.15}

    trapwire = next(row for row in result["rows"] if row["zone"] == "A")
    assert trapwire == {
        "zone": "A",
        "ability": "trapwire",
        "utility": "Cypher trapwire",
        "agent": "cypher",
        "thrown": False,
        "rounds": 2,
        "of": 4,
        "rate": 0.5,
        "ci": list(wilson(2, 4)),
        "league_rate": 0.4,
        "league_rounds": 5,
        "strength": "weak",
        "players": ["Alice", "Bob"],
        "median_t": 4,
    }
    spycam = next(row for row in result["rows"] if row["zone"] == "B")
    assert spycam["rounds"] == 2
    assert spycam["of"] == 4
    assert spycam["league_rate"] == 0.2
    assert spycam["median_t"] == 3
    outside = next(row for row in result["rows"] if row["zone"] == "(outside zones)")
    assert outside["rounds"] == 1
    assert outside["league_rate"] is None
    assert outside["strength"] == "weak"

    assert result["setups"] == [
        {
            "items": [
                {"utility": "Cypher trapwire", "ability": "trapwire", "zone": "A"},
                {"utility": "Cypher camera", "ability": "spycam", "zone": "B"},
            ],
            "rounds": 1,
            "rate": 0.25,
        },
        {
            "items": [{"utility": "Cypher trapwire", "ability": "trapwire", "zone": "A"}],
            "rounds": 1,
            "rate": 0.25,
        },
        {
            "items": [{"utility": "Cypher camera", "ability": "spycam", "zone": "B"}],
            "rounds": 1,
            "rate": 0.25,
        },
    ]
    assert result["points"] == [
        [10, 21, "trapwire", "A"],
        [12, 22, "trapwire", "A"],
        [30, 40, "spycam", "B"],
        [11, 22, "trapwire", "A"],
        [50, 60, "trapwire", "(outside zones)"],
    ]

    assert len(calls) == 5
    assert calls[0][1] == [7, "Ascent", "full", "force", "2025-01-01", "p1", "p2"]
    assert calls[1][1] == [7, "Ascent", "full", "force", "2025-01-01", "p1", "p2", 7]
    assert calls[2][1] == [7, "Ascent", "full", "force", "2025-01-01", "p1", "p2", 7] + list(SETUP)
    assert calls[3][1] == ["Ascent", "VCT", 7]
    assert calls[4][1] == ["Ascent", "VCT", 7] + list(SETUP)