import { useEffect, useMemo, useRef, useState } from 'react'
import { api, type Circuit, type TeamRow } from './api'
import Home from './Home'
import MapView from './MapView'
import { teamHref, useRoute } from './route'
import TeamDossier from './TeamDossier'

type Filter = 'all' | Circuit

const CIRCUIT_LABEL: Record<Filter, string> = { all: 'All', VCT: 'VCT', GC: 'Game Changers' }
const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

export default function App() {
  const [teams, setTeams] = useState<TeamRow[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [railOpen, setRailOpen] = useState(false)
  const searchRef = useRef<HTMLInputElement>(null)
  const route = useRoute()
  const teamId = route.team

  useEffect(() => {
    api.teams().then(setTeams).catch(e => setError(String(e)))
  }, [])

  // On a phone the team list folds away once a team is open
  useEffect(() => { setRailOpen(false) }, [teamId])

  // "/" jumps to the team search from anywhere
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement
      if (e.key === '/' && !typing) { e.preventDefault(); setRailOpen(true); searchRef.current?.focus() }
    }
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [])

  const { own, others } = useMemo(() => {
    const s = norm(search.trim())
    const rows = (teams ?? []).filter(t =>
      (filter === 'all' || t.circuit === filter) &&
      (!s || norm(t.name).includes(s) || norm(t.other_names ?? '').includes(s)))
    return {
      own: rows.filter(t => t.name.startsWith('Cloud9')).sort((a, b) => b.maps - a.maps),
      others: rows.filter(t => !t.name.startsWith('Cloud9')),
    }
  }, [teams, filter, search])

  const item = (t: TeamRow) => (
    <li key={t.team_id}>
      <a className={'team' + (t.team_id === teamId ? ' is-open' : '')} href={teamHref(t.team_id)}
         aria-current={t.team_id === teamId ? 'page' : undefined}>
        <span className="team-name">{t.name}
          {search && t.other_names && !norm(t.name).includes(norm(search.trim())) &&
            <span className="team-alias">was {t.other_names.split('; ')[0]}</span>}</span>
        <span className="team-meta">{t.maps} maps</span>
      </a>
    </li>
  )

  return (
    <div className="shell">
      <aside className={'rail' + (railOpen ? ' open' : '')}>
        <div className="rail-top">
          <a className="brand" href="#/" aria-label="C9 Scout home">
            <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 23 L16 7 L25 23" /><circle cx="16" cy="19.5" r="2.6" /></svg>
            <span>C9 Scout</span>
          </a>
          <button className="rail-toggle" aria-expanded={railOpen} onClick={() => setRailOpen(!railOpen)}>
            {railOpen ? 'Close' : 'Teams'}
          </button>
        </div>
        <div className="rail-body">
          <div className="segmented" role="radiogroup" aria-label="Circuit">
            {(['all', 'VCT', 'GC'] as Filter[]).map(f => (
              <button key={f} role="radio" aria-checked={filter === f} className={filter === f ? 'on' : ''}
                      onClick={() => setFilter(f)}>{CIRCUIT_LABEL[f]}</button>
            ))}
          </div>
          <div className="search-wrap">
            <input ref={searchRef} className="search" type="search" placeholder="Search teams" value={search}
                   onChange={e => setSearch(e.target.value)} aria-label="Search teams"
                   onKeyDown={e => {
                     const first = [...own, ...others][0]
                     if (e.key === 'Enter' && first) location.hash = teamHref(first.team_id)
                     if (e.key === 'Escape') { setSearch(''); e.currentTarget.blur() }
                   }} />
            {!search && <kbd className="search-key" aria-hidden="true">/</kbd>}
          </div>
          <nav className="teams" aria-label="Teams">
            {error && <p className="note">Can't reach the local API. Start it with <code>python run.py</code>.</p>}
            {!teams && !error && <div className="skeleton-list" aria-label="Loading teams">{Array.from({ length: 10 }, (_, i) => <span key={i} />)}</div>}
            {own.length > 0 && <>
              <h2 className="rail-heading">Cloud9</h2>
              <ul>{own.map(item)}</ul>
            </>}
            {others.length > 0 && <>
              <h2 className="rail-heading">Opponents, most recent first <span>{others.length}</span></h2>
              <ul>{others.map(item)}</ul>
            </>}
            {teams && own.length + others.length === 0 && (
              <p className="note">No team matches “{search}”{filter !== 'all' && <> in {CIRCUIT_LABEL[filter]}.{' '}
                <button className="linkish" onClick={() => setFilter('all')}>Search every circuit</button></>}.</p>
            )}
          </nav>
        </div>
      </aside>
      <main className="stage">
        {teamId && route.map ? <MapView key={teamId + route.map} route={route} />
          : teamId ? <TeamDossier key={teamId} teamId={teamId} />
            : <Home teams={teams} error={error} />}
      </main>
    </div>
  )
}
