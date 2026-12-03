# How AI and JetBrains tools built C9 Scout

C9 Scout was built in six weeks by one former VALORANT pro and AI coding agents.
This log records who did what, honestly, as the work happened.

## Who does what

| Part of the work | Done by |
|---|---|
| Product idea, what a coach needs, callout and Operator-style review, checking every insight against real games | Flavio (former pro player) |
| Data pipeline, API, web interface, first drafts of docs | Claude (Anthropic), in a claude.ai session working on the repo |
| Tests, refactors and in-IDE changes | Junie and Claude Agent inside PyCharm (JetBrains AI Ultimate) |
| Running, debugging and integrating everything | PyCharm (run configurations in `.idea/runConfigurations`) |
| Data exploration and query checks | DataGrip on `derived/c9scout.duckdb` (`sql/explore.sql`) |

## Log

| Date | Tool | Task | Result |
|---|---|---|---|
| 2026-11-28 | Claude | Explored the GRID feeds, wrote the extraction pipeline and the first scouting report | 857 series → parquet in ~15 min; G2 on Ascent report matches the official game index (12 maps, 247 rounds) |
| 2026-11-28 | Claude | Generated callout zones for 12 maps from Riot's callout points (walking-distance partition) | 100% of spike plants land inside a site zone on 11 of 12 maps |
| 2026-11-28 | Claude + Flavio | Tuned the round-type rule (eco was 2 of 103 G2 rounds with the first threshold) | Eco = no rifles and team equipment under 8,000: 67% full buy, 17% force, 10% pistol, 7% eco |
| 2026-11-28 | Claude | Defense tab: setup utility by zone with league baseline and Wilson intervals | Showed that G2's B-site razorvine (59%) is league-typical (57%); their real tells are elsewhere |
| 2026-11-28 | Junie (PyCharm) | "Write pytest tests for app/defense.py: wilson() and strength() edge cases, and a defense() test with a fake q function" | `tests/test_defense.py`, 10 tests, all passing; covers duplicate casts in one round and league rates computed on other teams only |
| 2026-11-28 | Claude | Wrote `AGENTS.md` so Junie and Claude Agent start with the project's rules (no GRID data in git, keep `web/dist` built) | Shared rules moved to `app/common.py`; Junie's 10 tests still pass after the refactor |
| 2026-11-28 | Claude | Attack and Operator tabs | G2 on Ascent: Op on attack in 21% of rounds against a 6% league rate; on defense they lose the Op in 39% of Op rounds against 53% |
| 2026-11-28 | Junie (PyCharm) | "Write pytest tests for app/attack.py and app/operator.py in the style of tests/test_defense.py" | `tests/test_attack.py` and `tests/test_operator.py` with synthetic fixtures only (no GRID rows, as AGENTS.md asks); 15 tests passing, covering plant-pace thresholds, missing times and both Operator sides |
| 2026-11-28 | Claude | Summary tab: ranks every rate against the league and applies anti-strat rules from `rules/antistrat.yaml` | First ranking put 1-in-47 events on top (league near 0%); fixed with a minimum count, an 8-point gap and a floor on the league rate. Self-scouting example: Cloud9 put the Killjoy turret in C Garage on Haven in 50% of defense rounds (league 11%) |
| 2026-11-29 | Claude | Self-scout ("what opponents can read about you") and printable brief | Habits for all maps of a team computed in parallel and cached: first load from 12 s to 1.3 s. Cloud9's most readable map is Haven (15 habits) |
| 2026-11-29 | Claude | Polish for submission: `run.py` installs missing packages and rebuilds a stale database by itself; thrown utility labelled as "thrown from"; Summit zones (3 games, approximate); anti-strat rules rewritten (still drafts); `docs/METHODOLOGY.md` | Clean-install test as a judge would run it: fresh clone + empty virtualenv + `python run.py` |
| 2026-11-29 | Flavio | Reviewed the 16 anti-strat rules one by one (all approved, now `reviewed: true`) and the defender Operator style of every zone on Ascent, Haven, Lotus and Pearl | 9 zones moved from aggressive to passive (Haven B Back, C Link, C Window; Lotus A Link, C Hall, C Waterfall; Pearl A Dugout, B Hall, B Screen): the automatic guess called them aggressive because they are far from the defender spawn |
| 2026-12-02 | Claude | QA pass before submitting: API sweep of every team, map and tab (4,776 calls) and a browser test of every flow; then a usability pass (landing page, filters in the URL, sticky tabs, phone layout) | Found that Haven and Icebox map backgrounds were shrunk into a corner by ~1% off-map positions; fixed with a test. Summary no longer waits up to 14 s for a map background |
| 2026-12-02 | Claude + Kokoro TTS | Demo video: frame-by-frame screen film of the real app (smooth cursor, zooms on the numbers being discussed), voice-over synthesized with Kokoro TTS, captions burned in, generated music bed | Flavio picked the version with music |
| 2026-11-28 | DataGrip | Ran `sql/explore.sql` against the DuckDB file | Found and fixed a storage-format mismatch (DuckDB 2.0 file vs DataGrip's 1.x driver): the database is now written in the v1.1 format |

## What worked, what didn't

- Agents were fastest on well-specified tasks with a clear check (tests, a number to match).
- Domain calls stayed human: which zones count as aggressive Operator angles, and whether a pattern is real or just how everyone plays the agent.
- The league baseline came from asking "would a coach believe this number?": the first prototype reported raw rates, which made league-standard habits look like scouting insights.
