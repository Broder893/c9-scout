import { useEffect, useState } from 'react'
import { api, type MapRow, type Team } from './api'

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
            <a className="map-name" href={`#/team/${encodeURIComponent(teamId)}/map/${m.map}`}>{cap(m.map)}</a>
            <div className="map-record">
              <strong>{m.maps_won ?? 0}–{m.maps_played - (m.maps_won ?? 0)}</strong>
              <span>{m.maps_played} {m.maps_played === 1 ? 'map' : 'maps'}, last {date(m.last_played)}</span>
            </div>
            <SideBar value={m.atk_round_win} rounds={m.atk_rounds} side="atk" />
            <SideBar value={m.def_round_win} rounds={m.def_rounds} side="def" />
          </li>
        ))}
      </ol>
      <p className="note">Open a map to see their defensive setups. Maps with fewer than 3 games are dimmed: too few to read a pattern.</p>
    </section>
  )
}

export default function TeamDossier({ teamId }: { teamId: string }) {
  const [team, setTeam] = useState<Team | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.team(teamId).then(setTeam).catch(e => setError(String(e))) }, [teamId])

  if (error) return <div className="empty"><h1>Team not found</h1><p>{error}</p></div>
  if (!team) return <div className="empty"><p className="note">Loading dossier…</p></div>
  const total = team.maps.reduce((a, m) => a + m.maps_played, 0)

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
    </article>
  )
}
