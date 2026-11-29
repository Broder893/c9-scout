import { useEffect, useState } from 'react'
import { api, mapApi, summaryApi, tabApi, type Attack, type Defense, type DefenseQuery, type MapZones, type Operator, type RoundType, type Summary, type Team } from './api'
import AttackTab from './AttackTab'
import DefenseTab from './DefenseTab'
import { cap, Segmented } from './mapkit'
import OperatorTab from './OperatorTab'
import SummaryTab from './SummaryTab'

export type Tab = 'summary' | 'defense' | 'attack' | 'operator'
const TABS: [Tab, string][] = [['summary', 'Summary'], ['defense', 'Defense'], ['attack', 'Attack'], ['operator', 'Operator']]
const ROUND_LABEL: Record<RoundType | 'all', string> = { all: 'All rounds', pistol: 'Pistol', eco: 'Eco', force: 'Force', full: 'Full buy' }
const SUB: Record<Tab, string> = { summary: 'at a glance', defense: 'on defense', attack: 'on attack', operator: 'with the Operator' }

type Data = { tab: 'summary'; d: Summary } | { tab: 'defense'; d: Defense } | { tab: 'attack'; d: Attack } | { tab: 'operator'; d: Operator }

export default function MapView({ teamId, map, tab }: { teamId: string; map: string; tab: Tab }) {
  const [team, setTeam] = useState<Team | null>(null)
  const [zones, setZones] = useState<MapZones | null>(null)
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [f, setF] = useState<DefenseQuery>({ roundType: 'all', period: 'all', roster: 'all' })
  const base = `#/team/${encodeURIComponent(teamId)}/map/${map}`

  useEffect(() => { api.team(teamId).then(setTeam).catch(() => {}) }, [teamId])
  useEffect(() => { mapApi.zones(map).then(setZones).catch(e => setError(String(e))) }, [map])
  useEffect(() => {
    let live = true
    setError(null)
    const p: Promise<Data> = tab === 'summary' ? summaryApi.get(teamId, map, f).then(d => ({ tab, d }))
      : tab === 'defense' ? mapApi.defense(teamId, map, f).then(d => ({ tab, d }))
      : tab === 'attack' ? tabApi.attack(teamId, map, f).then(d => ({ tab, d }))
        : tabApi.operator(teamId, map, f).then(d => ({ tab, d }))
    p.then(d => live && setData(d)).catch(e => live && setError(String(e)))
    return () => { live = false }
  }, [teamId, map, tab, f])

  const others = team?.maps.map(m => m.map).filter(m => m !== map) ?? []
  const shown = data && data.tab === tab ? data : null
  const sample = shown && (shown.tab === 'operator'
    ? { rounds: shown.d.defense.rounds + shown.d.attack.rounds, maps: Math.max(shown.d.defense.maps ?? 0, shown.d.attack.maps ?? 0) }
    : { rounds: shown.d.rounds, maps: shown.d.maps })
  const since = shown?.d.filters.since

  return (
    <article className="mapview">
      <nav className="crumbs">
        <a href={`#/team/${encodeURIComponent(teamId)}`}>{team?.name ?? 'Team'}</a>
        {others.length > 0 && <span className="switch">
          {others.slice(0, 8).map(m => <a key={m} href={`#/team/${encodeURIComponent(teamId)}/map/${m}/${tab}`}>{cap(m)}</a>)}
        </span>}
      </nav>
      <header className="map-head">
        <h1>{cap(map)}</h1>
        <p className="sub">
          {team?.name} {SUB[tab]}.{' '}
          {sample && <>{sample.rounds} rounds in {sample.maps} {sample.maps === 1 ? 'map' : 'maps'}
            {since && <> since {new Date(since).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}</>}.</>}
        </p>
      </header>

      <nav className="tabs" aria-label="Map tabs">
        {TABS.map(([t, label]) => <a key={t} href={`${base}/${t}`} className={t === tab ? 'on' : ''}
                                     aria-current={t === tab ? 'page' : undefined}>{label}</a>)}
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
        {tab === 'summary' && shown && <button className="print-btn" onClick={() => window.print()}>Print brief</button>}
      </div>
      {shown && <p className="print-head">
        C9 Scout brief: {team?.name} on {cap(map)}. {ROUND_LABEL[f.roundType]}, {f.period === '6m' ? 'last 6 months' : 'all data'}
        {f.roster === 'current' ? ', current lineup only' : ''}. Printed {new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}.
      </p>}

      {error && <p className="note">{error}</p>}
      {!shown && !error && <p className="note">Loading…</p>}
      {shown && zones && (sample?.rounds === 0
        ? <p className="empty-inline">No rounds match these filters. Try All rounds or All data.</p>
        : shown.tab === 'summary' ? <SummaryTab data={shown.d} base={base} />
        : shown.tab === 'defense' ? <DefenseTab zones={zones} data={shown.d} />
          : shown.tab === 'attack' ? <AttackTab zones={zones} data={shown.d} />
            : <OperatorTab zones={zones} data={shown.d} />)}
    </article>
  )
}
