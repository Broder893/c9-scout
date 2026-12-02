import { useEffect, useState } from 'react'
import { api, mapApi, summaryApi, tabApi, type Attack, type Defense, type DefenseQuery, type MapZones, type Operator, type RoundType, type Summary, type Team } from './api'
import AttackTab from './AttackTab'
import DefenseTab from './DefenseTab'
import { cap, Segmented, Skeleton } from './mapkit'
import OperatorTab from './OperatorTab'
import { mapHref, queryOf, teamHref, type Route, type Tab } from './route'
import SummaryTab from './SummaryTab'

export type { Tab } from './route'
const TABS: [Tab, string, string][] = [
  ['summary', 'Summary', 'What sets them apart'], ['defense', 'Defense', 'Sentinel setups'],
  ['attack', 'Attack', 'Sites, pace, first duels'], ['operator', 'Operator', 'Who, where, when'],
]
const ROUND_LABEL: Record<RoundType | 'all', string> = { all: 'All rounds', pistol: 'Pistol', eco: 'Eco', force: 'Force', full: 'Full buy' }
const SUB: Record<Tab, string> = { summary: 'at a glance', defense: 'on defense', attack: 'on attack', operator: 'with the Operator' }

type Data = { tab: 'summary'; d: Summary } | { tab: 'defense'; d: Defense } | { tab: 'attack'; d: Attack } | { tab: 'operator'; d: Operator }

export default function MapView({ route }: { route: Route }) {
  const teamId = route.team!, map = route.map!, tab = route.tab, f = route.f
  const [team, setTeam] = useState<Team | null>(null)
  const [teamError, setTeamError] = useState(false)
  const [zones, setZones] = useState<MapZones | null>(null)
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fkey = queryOf(f)
  const setF = (next: DefenseQuery) => location.replace(mapHref(teamId, map, tab, next))
  const played = team ? team.maps.some(m => m.map === map) : null

  useEffect(() => { api.team(teamId).then(setTeam).catch(() => setTeamError(true)) }, [teamId])
  useEffect(() => { if (tab !== 'summary') mapApi.zones(map).then(setZones).catch(e => setError(String(e))) }, [map, tab])
  useEffect(() => {
    if (played === false) return
    let live = true
    setError(null)
    const p: Promise<Data> = tab === 'summary' ? summaryApi.get(teamId, map, f).then(d => ({ tab, d }))
      : tab === 'defense' ? mapApi.defense(teamId, map, f).then(d => ({ tab, d }))
      : tab === 'attack' ? tabApi.attack(teamId, map, f).then(d => ({ tab, d }))
        : tabApi.operator(teamId, map, f).then(d => ({ tab, d }))
    p.then(d => live && setData(d)).catch(e => live && setError(String(e)))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [teamId, map, tab, fkey, played])

  // Keys 1-4 switch tabs
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return
      const i = Number(e.key) - 1
      if (i >= 0 && i < TABS.length) location.hash = mapHref(teamId, map, TABS[i][0], f)
    }
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [teamId, map, fkey])  // eslint-disable-line react-hooks/exhaustive-deps

  if (teamError) return <NotFound title="Team not found" text="This link points to a team that is not in the data." />
  if (team && played === false) return (
    <NotFound title={`No ${cap(map)} for ${team.name}`}
              text={`${team.name} have no rounds on ${cap(map)} in this sample. Pick one of the maps they played:`}>
      <div className="map-switch">{team.maps.map(m => <a key={m.map} href={mapHref(teamId, m.map, tab, f)}>{cap(m.map)}</a>)}</div>
    </NotFound>
  )

  const shown = data && data.tab === tab ? data : null
  const sample = shown && (shown.tab === 'operator'
    ? { rounds: shown.d.defense.rounds + shown.d.attack.rounds, maps: Math.max(shown.d.defense.maps ?? 0, shown.d.attack.maps ?? 0) }
    : { rounds: shown.d.rounds, maps: shown.d.maps })
  const since = shown?.d.filters.since
  const filtered = f.roundType !== 'all' || f.period !== 'all' || f.roster !== 'all'
  const base = `${teamHref(teamId)}/map/${map}`
  const ready = shown && (tab === 'summary' || zones)

  return (
    <article className="mapview">
      <header className="map-head" style={{ ['--bg' as string]: `url(/api/maps/${map}/background.png)` }}>
        <a className="back" href={teamHref(teamId)}>{team?.name ?? 'Team'}</a>
        <h1>{cap(map)}</h1>
        <p className="sub">
          {team?.name} {SUB[tab]}.{' '}
          {sample && <>{sample.rounds} rounds in {sample.maps} {sample.maps === 1 ? 'map' : 'maps'}
            {since && <> since {new Date(since).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}</>}.</>}
        </p>
        {team && team.maps.length > 1 && (
          <nav className="map-switch" aria-label="Other maps">
            {team.maps.map(m => (
              <a key={m.map} href={mapHref(teamId, m.map, tab, f)} className={m.map === map ? 'on' : ''}
                 aria-current={m.map === map ? 'page' : undefined} title={`${m.maps_played} maps`}>{cap(m.map)}</a>
            ))}
          </nav>
        )}
      </header>

      <div className="mapbar">
        <nav className="tabs" aria-label="Map tabs">
          {TABS.map(([t, label, hint], i) => (
            <a key={t} href={mapHref(teamId, map, t, f)} className={t === tab ? 'on' : ''}
               aria-current={t === tab ? 'page' : undefined} title={`${hint} (key ${i + 1})`}>
              {label}<span className="tab-hint">{hint}</span>
            </a>
          ))}
        </nav>
        <div className="filters">
          <Segmented label="Round type" value={f.roundType}
                     options={(['all', 'pistol', 'eco', 'force', 'full'] as const).map(v => [v, ROUND_LABEL[v]])}
                     onChange={v => setF({ ...f, roundType: v })} />
          <Segmented label="Period" value={f.period} options={[['all', 'All data'], ['6m', 'Last 6 months']]}
                     onChange={v => setF({ ...f, period: v })} />
          <label className="check">
            <input type="checkbox" checked={f.roster === 'current'}
                   onChange={e => setF({ ...f, roster: e.target.checked ? 'current' : 'all' })} />
            Current lineup only
          </label>
          {filtered && <button className="reset" onClick={() => setF({ roundType: 'all', period: 'all', roster: 'all' })}>Reset filters</button>}
          {tab === 'summary' && shown && <button className="print-btn" onClick={() => window.print()}>Print brief</button>}
        </div>
      </div>
      {shown && <p className="print-head">
        C9 Scout brief: {team?.name} on {cap(map)}. {ROUND_LABEL[f.roundType]}, {f.period === '6m' ? 'last 6 months' : 'all data'}
        {f.roster === 'current' ? ', current lineup only' : ''}. Printed {new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}.
      </p>}

      {error && <p className="error-box">Something went wrong loading this tab ({error}). Check that <code>python run.py</code> is still running, then reload.</p>}
      {!ready && !error && <Skeleton kind="tab" />}
      {ready && (
        <div className="tab-body" key={tab}>
          {sample?.rounds === 0
            ? <div className="empty-inline">
                <p>No rounds match these filters.</p>
                <button className="reset" onClick={() => setF({ roundType: 'all', period: 'all', roster: 'all' })}>Reset filters</button>
              </div>
            : shown.tab === 'summary' ? <SummaryTab data={shown.d} base={base} q={fkey} />
            : shown.tab === 'defense' ? <DefenseTab zones={zones!} data={shown.d} />
              : shown.tab === 'attack' ? <AttackTab zones={zones!} data={shown.d} />
                : <OperatorTab zones={zones!} data={shown.d} />}
        </div>
      )}
    </article>
  )
}

function NotFound({ title, text, children }: { title: string; text: string; children?: React.ReactNode }) {
  return (
    <div className="empty">
      <h1>{title}</h1>
      <p>{text}</p>
      {children}
      <p><a className="linkish" href="#/">Back to the start</a></p>
    </div>
  )
}
