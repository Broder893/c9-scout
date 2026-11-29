# Methodology

C9 Scout answers one question for a Cloud9 coach preparing a match: **what does this opponent do on this map
that other teams don't, and how sure are we?**

## Data

GRID esports feeds from the Sky's The Limit starter repo: 817 valid VALORANT series, 1,983 maps and
40,624 rounds (VCT Americas, Masters and Game Changers, January 2025 to September 2026), plus the ability
supplement with 3D positions and aim at each cast. `pipeline/extract.py` turns the feeds into five tables:
rounds, end-of-freeze-time loadouts (1 row per player per round), ability casts (1.4 M), kills (298 k) and
spike plants (29 k). Nothing derived from the data leaves the user's machine.

## Map zones

Raw coordinates mean nothing to a coach, callouts do. Each map's walkable area is rebuilt from every position
in the data (no Riot assets), then split among Riot's callout points by **walking distance** (a breadth-first
search on a 50 cm grid), so a zone never crosses a wall. Check: 100% of spike plants fall in a site zone on
11 of 12 maps (98% on Bind). Points against walls get a 4 m snap to the nearest zone. A former pro player
reviews the zones and sets, for each one, whether a defending Operator there is aggressive or passive.

## The comparison that makes a number useful

A raw rate is misleading: G2's Vyse razorvine on Ascent B site (59% of defense rounds) looks like a habit,
but every other team with Vyse does it 57% of the time. So every rate is compared with the **league rate**:
every other team on the same map, side and circuit. For utility, both rates only count rounds in which the
team played that agent.

Each rate gets a 95% Wilson interval and a verdict:

| Verdict | Rule |
|---|---|
| Above / below league | 30+ rounds and the league rate outside the interval |
| Leans above / below | 10+ rounds and the league rate outside the interval |
| Typical | 30+ rounds and the league rate inside |
| Too close to call | 10–29 rounds and the league rate inside |
| Few rounds | under 10 rounds |

## From numbers to a summary

The Summary tab turns every rate of the Defense, Attack and Operator tabs into a candidate (50–70 per team
and map) and keeps a **tendency** only if it has 10+ rounds, differs from the league by 8+ points, has the league
outside its interval, and happens often enough (5+ rounds, or an expected league count of 5+ for "rarely").
Tendencies are ranked by distance from the league in standard errors, with at most two of the same kind.

Anti-strat advice comes from `rules/antistrat.yaml`, a plain playbook written for coaches: each rule names a
metric, a direction and a sentence. Advice always shows the number that triggered it; rules stay marked as
drafts until a player has reviewed them.

## Definitions

- Time in round: seconds after freeze time ends.
- Round type per team: pistol (rounds 1 and 13), eco (no rifles, equipment under 8,000), full buy (4+ rifles or
  Operators), force (the rest). Over the data: 67% full, 17% force, 10% pistol, 7% eco.
- Setup utility: a Sentinel ability used before 5 s into the round. Its zone is where the player stood;
  for thrown utility (razorvine, nanoswarm, gravnet, cage) that is where it was thrown from, and the app says so.
- Opening duel: the round's first kill, located where the team's own player stood.
- Operator rounds: a player held an Operator at the end of freeze time.

## Known limits

- GRID records where a player stood when using an ability, not where the ability landed.
- VCT Americas positions are sampled at 1 Hz (Masters and Game Changers at 5 Hz).
- Rosters change: the "current lineup only" filter keeps rounds with 4+ of the team's latest players.
- Summit has three games: its zones are approximate.
