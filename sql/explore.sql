-- C9 Scout: exploration queries for DataGrip.
-- Data source: DuckDB, file derived/c9scout.duckdb, connection set to READ-ONLY
-- (the app keeps the file open, and several read-only connections can share it).

-- 1. Who did Cloud9 play most, and how did it go?
with c9 as (select team_id from teams where name in ('Cloud9', 'Cloud9 GC')),
maps as (
    select g.game_id, g.map,
           case when g.team1_id in (select team_id from c9) then g.team2_name else g.team1_name end as opponent,
           g.winner_team_id in (select team_id from c9) as c9_won
    from games g
    where g.session_valid = 'True'
      and (g.team1_id in (select team_id from c9) or g.team2_id in (select team_id from c9)))
select opponent, count(*) as maps, sum(c9_won::int) as c9_won
from maps group by opponent order by maps desc;

-- 2. Which site does a team plant on, by map? (change the team name)
select p.map, p.site, count(*) as plants,
       round(100.0 * count(*) / sum(count(*)) over (partition by p.map), 1) as pct
from plants p join teams t on t.team_id = p.team_id
where t.name = 'G2 Esports'
group by p.map, p.site order by p.map, plants desc;

-- 3. Sentinel setup utility on defense, by zone (before 5 s into the round)
select c.zone, c.ability, count(distinct c.game_id || '-' || c.round) as rounds
from casts c join teams t on t.team_id = c.team_id
where t.name = 'G2 Esports' and c.map = 'ascent' and c.side = 'defender'
  and c.ability in ('trapwire', 'spycam', 'cyber-cage', 'alarmbot', 'turret', 'nanoswarm',
                    'trademark', 'rendezvous', 'razorvine', 'shear', 'arc-rose',
                    'gravnet', 'sonic-sensor', 'barrier-mesh')
  and (c.t_rel is null or c.t_rel <= 5)
group by c.zone, c.ability order by rounds desc;

-- 4. Operator kills on defense: aggressive vs passive angles, per team
select t.name, k.op_style, count(*) as op_kills, round(median(k.t_rel)) as median_s
from kills k join teams t on t.team_id = k.team_id
where k.weapon = 'operator' and k.side = 'defender' and k.op_style is not null
group by t.name, k.op_style having count(*) >= 20 order by t.name, k.op_style;

-- 5. Round win rate by economy, attack vs defense, whole dataset
select def_type as defense_buy, atk_type as attack_buy, count(*) as rounds,
       round(100 * avg((winner_team = defender_team)::int), 1) as defense_win_pct
from rounds where def_type <> 'pistol'
group by def_type, atk_type order by defense_buy, attack_buy;
