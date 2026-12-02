import { useEffect, useState } from 'react'
import { api, readabilityApi, type MapRow, type Readability, type Team } from './api'
import { Skeleton } from './mapkit'
import { mapHref } from './route'

const pct = (v: number | null) => (v == null ? '–' : `${Math.round(v * 100)}%`)
const date = (d: string) => new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const agent = (s: string) => (s === 'kay/o' ? 'KAY/O' : cap(s))

function SideBar({ value, rounds, side }: { value: number | null; rounds: number; side: 'atk' | 'def' }) {
  const w = value == null ? 0 : value * 100
  return (
    <div className={`side side-${side}`} title={`${pct(value)} of ${rounds} ${side === 'atk' ? 'attack' : 'defense'} rounds won`}>
      <div className="track">
        <div className="fill" style={{ width: `${w}%` }} />
        <div className="half" />
      </div>
      <span className="side-value">{pct(value)}</span>
      <span className="side-n">{rounds} rds</span>
    </div>
  )
}

function MapPool({ maps, teamId }: { maps: MapRow[]; teamId: string }) {
  return (
    <section className="pool" aria-labelledby="pool-h">
      <div className="pool-head">
        <h2 id="pool-h">Map pool</h2>
        <p className="legend">
          <span className="key key-atk" /> Attack rounds won
          <span className="key key-def" /> Defense rounds won
          <span className="key key-half" /> 50%
        </p>
      </div>
      <ol className="maps">
        {maps.map(m => (
          <li key={m.map} className={m.maps_played < 3 ? 'map thin' : 'map'}>
            <a className="map-name" href={mapHref(teamId, m.map)}>
              <img className="thumb" src={`/api/maps/${m.map}/background.png`} alt="" loading="lazy" />
              {cap(m.map)}</a>
            <div className="map-record">
              <strong>{m.maps_won ?? 0}–{m.maps_played - (m.maps_won ?? 0)}</strong>
              <span>{m.maps_played} {m.maps_played === 1 ? 'map' : 'maps'}, last {date(m.last_played)}</span>
            </div>
            <SideBar value={m.atk_round_win} rounds={m.atk_rounds} side="atk" />
            <SideBar value={m.def_round_win} rounds={m.def_rounds} side="def" />
          </li>
        ))}
      </ol>
      <p className="note">Open a map for their summary, defensive setups, attack patterns and Operator habits. Maps with fewer than 3 games are dimmed: too few to read a pattern.</p>
    </section>
  )
}

function Habits({ team }: { team: Team }) {
  const [data, setData] = useState<Readability | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => { readabilityApi.get(team.team_id).then(setData).catch(() => setError(true)) }, [team.team_id])
  const own = team.name.startsWith('Cloud9')
  const max = Math.max(1, ...(data?.maps.map(m => m.habits) ?? [1]))
  // The sentences come from the Summary rules, written about an opponent; self-scout speaks to you
  const voice = (t: string) => own ? t.replace(/^They /, 'You ').replace(/^Their /, 'Your ') : t
  return (
    <section className="habits" aria-labelledby="habits-h">
      <h2 id="habits-h">{own ? 'What opponents can read about you' : 'Their most readable habits'}</h2>
      <p className="lede">{own
        ? 'Self-scout: on each map, the numbers where you play clearly differently from every other team. Each one is something an opponent can prepare for.'
        : 'On each map, the numbers where they play clearly differently from every other team. Open a map for the full summary and anti-strat advice.'}</p>
      {error && <p className="note">Could not compute the habits.</p>}
      {!data && !error && <p className="note pulse">Comparing every map with the league…</p>}
      {data && <ol className="habit-maps">
        {data.maps.map(m => (
          <li key={m.map} className={m.maps_played < 3 ? 'thin' : ''}>
            <a className="hm-name" href={mapHref(team.team_id, m.map)}>{cap(m.map)}</a>
            <div className="hm-count">
              <div className="hm-bar"><div style={{ width: `${(m.habits / max) * 100}%` }} /></div>
              <span><strong>{m.habits}</strong> {m.habits === 1 ? 'habit' : 'habits'}</span>
            </div>
            <ul className="hm-top">
              {m.top.length === 0 && <li className="muted">Nothing clearly different from the league in {m.rounds} rounds.</li>}
              {m.top.map((t, i) => <li key={i}>{voice(t.text)}<span className="muted"> ({t.k} of {t.n}, league {Math.round(t.league * 100)}%)</span></li>)}
            </ul>
          </li>
        ))}
      </ol>}
    </section>
  )
}

export default function TeamDossier({ teamId }: { teamId: string }) {
  const [team, setTeam] = useState<Team | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.team(teamId).then(setTeam).catch(e => setError(String(e))) }, [teamId])

  if (error) return (
    <div className="empty"><h1>Team not found</h1><p>This link points to a team that is not in the data.</p>
      <p><a className="linkish" href="#/">Back to the start</a></p></div>
  )
  if (!team) return <Skeleton kind="dossier" />
  const total = team.maps.reduce((a, m) => a + m.maps_played, 0)
  const won = team.maps.reduce((a, m) => a + (m.maps_won ?? 0), 0)
  const solid = team.maps.filter(m => m.maps_played >= 3)
  const rate = (m: MapRow) => (m.maps_won ?? 0) / m.maps_played
  const best = solid.length ? solid.reduce((a, m) => (rate(m) > rate(a) ? m : a)) : null
  const worst = solid.length > 1 ? solid.reduce((a, m) => (rate(m) < rate(a) ? m : a)) : null

  return (
    <article className="dossier">
      <header className="dossier-head">
        <h1>{team.name}</h1>
        <p className="sub">
          {total} maps in the sample.
          {team.latest && <> Last seen {date(team.latest.date)} at {team.latest.event}.</>}
          {team.other_names && <> Also played as {team.other_names.replaceAll('; ', ', ')}.</>}
        </p>
      </header>
      <dl className="quick">
        <div><dt>Map record</dt><dd>{won}–{total - won}</dd><span>{pct(total ? won / total : null)} of maps won</span></div>
        {best && <div><dt>Best map</dt><dd><a href={mapHref(team.team_id, best.map)}>{cap(best.map)}</a></dd>
          <span>{best.maps_won}–{best.maps_played - (best.maps_won ?? 0)}</span></div>}
        {worst && worst.map !== best?.map && <div><dt>Weakest map</dt><dd><a href={mapHref(team.team_id, worst.map)}>{cap(worst.map)}</a></dd>
          <span>{worst.maps_won ?? 0}–{worst.maps_played - (worst.maps_won ?? 0)}</span></div>}
        <div><dt>Most played</dt><dd><a href={mapHref(team.team_id, team.maps[0].map)}>{cap(team.maps[0].map)}</a></dd>
          <span>{team.maps[0].maps_played} maps</span></div>
      </dl>
      {team.roster.length > 0 && (
        <section className="lineup" aria-labelledby="lineup-h">
          <h2 id="lineup-h">Latest lineup <span>on {cap(team.latest!.map)}</span></h2>
          <ul>
            {team.roster.map(p => (
              <li key={p.player_id}><strong>{p.player_name}</strong><span>{agent(p.character_name)}</span></li>
            ))}
          </ul>
        </section>
      )}
      <MapPool maps={team.maps} teamId={team.team_id} />
      <Habits team={team} />
    </article>
  )
}
