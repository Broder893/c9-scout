import { useEffect, useMemo, useState } from 'react'
import { api, type Circuit, type TeamRow } from './api'
import MapView, { type Tab } from './MapView'
import TeamDossier from './TeamDossier'

type Filter = 'all' | Circuit

const CIRCUIT_LABEL: Record<Filter, string> = { all: 'All', VCT: 'VCT', GC: 'Game Changers' }

interface Route { team: string | null; map: string | null; tab: Tab }

function useRoute(): [Route, (team: string) => void] {
  const read = (): Route => {
    const m = location.hash.match(/^#\/team\/([^/]+)(?:\/map\/([a-z]+)(?:\/(summary|defense|attack|operator))?)?$/)
    return { team: m ? decodeURIComponent(m[1]) : null, map: m?.[2] ?? null, tab: (m?.[3] as Tab) ?? 'summary' }
  }
  const [route, setRoute] = useState<Route>(read)
  useEffect(() => {
    const on = () => { setRoute(read()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return [route, (team: string) => { location.hash = `/team/${encodeURIComponent(team)}` }]
}

export default function App() {
  const [teams, setTeams] = useState<TeamRow[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [route, openTeam] = useRoute()
  const teamId = route.team

  useEffect(() => {
    api.teams().then(setTeams).catch(e => setError(String(e)))
  }, [])

  const { own, others } = useMemo(() => {
    const s = search.trim().toLowerCase()
    const rows = (teams ?? []).filter(t =>
      (filter === 'all' || t.circuit === filter) && (!s || t.name.toLowerCase().includes(s)))
    return {
      own: rows.filter(t => t.name.startsWith('Cloud9')),
      others: rows.filter(t => !t.name.startsWith('Cloud9')),
    }
  }, [teams, filter, search])

  const item = (t: TeamRow) => (
    <li key={t.team_id}>
      <button className={'team' + (t.team_id === teamId ? ' is-open' : '')} onClick={() => openTeam(t.team_id)}>
        <span className="team-name">{t.name}</span>
        <span className="team-meta">{t.maps} maps</span>
      </button>
    </li>
  )

  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 23 L16 7 L25 23" /><circle cx="16" cy="19.5" r="2.6" /></svg>
          <span>C9 Scout</span>
        </div>
        <div className="segmented" role="radiogroup" aria-label="Circuit">
          {(['all', 'VCT', 'GC'] as Filter[]).map(f => (
            <button key={f} role="radio" aria-checked={filter === f} className={filter === f ? 'on' : ''}
                    onClick={() => setFilter(f)}>{CIRCUIT_LABEL[f]}</button>
          ))}
        </div>
        <input className="search" type="search" placeholder="Search teams" value={search}
               onChange={e => setSearch(e.target.value)} aria-label="Search teams" />
        <nav className="teams" aria-label="Teams">
          {error && <p className="note">Can't reach the local API. Start it with <code>python run.py</code>.</p>}
          {!teams && !error && <p className="note">Loading teams…</p>}
          {own.length > 0 && <>
            <h2 className="rail-heading">Cloud9</h2>
            <ul>{own.map(item)}</ul>
          </>}
          {others.length > 0 && <>
            <h2 className="rail-heading">Opponents, most recent first</h2>
            <ul>{others.map(item)}</ul>
          </>}
          {teams && own.length + others.length === 0 && <p className="note">No team matches “{search}”.</p>}
        </nav>
      </aside>
      <main className="stage">
        {teamId && route.map ? <MapView key={teamId + route.map} teamId={teamId} map={route.map} tab={route.tab} />
          : teamId ? <TeamDossier key={teamId} teamId={teamId} /> : (
          <div className="empty">
            <h1>Scout an opponent</h1>
            <p>Pick a team on the left to see their map pool, lineup and tendencies.
              Every number shows how many rounds it comes from.</p>
          </div>
        )}
      </main>
    </div>
  )
}
