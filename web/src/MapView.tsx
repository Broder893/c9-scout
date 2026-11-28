import { useEffect, useMemo, useState } from 'react'
import { api, mapApi, type Defense, type DefenseQuery, type DefenseRow, type MapZones, type RoundType, type Team } from './api'

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const pct = (v: number) => `${Math.round(v * 100)}%`
const AGENT_COLOR: Record<string, string> = {
  vyse: '#b892f5', killjoy: '#f2c94c', cypher: '#e4dccb', chamber: '#d9a066',
  deadlock: '#8fd3e8', veto: '#f2918a', sage: '#7ed8b2',
}
const agentName = (a: string) => (a === 'kay/o' ? 'KAY/O' : cap(a))
/** What a coach should read from a row: direction against the league, and how sure we are. */
function pattern(r: DefenseRow): { text: string; cls: string; help: string } {
  const differs = r.league_rate != null && (r.league_rate < r.ci[0] || r.league_rate > r.ci[1])
  const dir = r.league_rate != null && r.rate > r.league_rate ? 'Above' : 'Below'
  const range = `95% range ${pct(r.ci[0])}–${pct(r.ci[1])}`
  if (r.strength === 'strong') return { text: `${dir} league`, cls: 's-strong', help: `${r.of} rounds, clearly ${dir.toLowerCase()} the league (${range})` }
  if (r.strength === 'medium' && differs) return { text: `Leans ${dir.toLowerCase()}`, cls: 's-medium', help: `${r.of} rounds, ${range}: more games would confirm it` }
  if (r.strength === 'medium') return { text: 'Typical', cls: 's-typical', help: `${r.of} rounds, in line with the league (${range})` }
  return { text: 'Few rounds', cls: 's-weak', help: `Only ${r.of} rounds: too few to rely on` }
}
const ROUND_LABEL: Record<RoundType | 'all', string> = { all: 'All rounds', pistol: 'Pistol', eco: 'Eco', force: 'Force', full: 'Full buy' }
const rowKey = (r: { zone: string; ability: string }) => `${r.zone}|${r.ability}`

function Segmented<T extends string>({ value, options, label, onChange }:
  { value: T; options: [T, string][]; label: string; onChange: (v: T) => void }) {
  return (
    <div className="segmented inline" role="radiogroup" aria-label={label}>
      {options.map(([v, text]) => (
        <button key={v} role="radio" aria-checked={value === v} className={value === v ? 'on' : ''}
                onClick={() => onChange(v)}>{text}</button>
      ))}
    </div>
  )
}

function TacticalMap({ zones, data, focus, onFocus }:
  { zones: MapZones; data: Defense; focus: string | null; onFocus: (k: string | null) => void }) {
  const [x0, x1, y0, y1] = zones.extent
  const W = x1 - x0, H = y1 - y0
  const X = (x: number) => x - x0, Y = (y: number) => y1 - y
  const active = new Set(data.rows.map(r => r.zone))
  const focusZone = focus?.split('|')[0]
  const focusAbility = focus?.split('|')[1]
  const agentOf = useMemo(() => Object.fromEntries(data.rows.map(r => [r.ability, r.agent])), [data])
  return (
    <svg className="tmap" viewBox={`0 0 ${W} ${H}`} role="img"
         aria-label={`Map of ${zones.map} with ${data.points.length} setup utility placements`}>
      <image href={`/api/maps/${zones.map}/background.png`} x={0} y={0} width={W} height={H} />
      {zones.zones.filter(z => z.kind === 'callout').map(z => {
        const on = z.name === focusZone
        return (
          <polygon key={z.name} points={z.points.map(([x, y]) => `${X(x)},${Y(y)}`).join(' ')}
                   className={'zone' + (on ? ' on' : '') + (active.has(z.name) ? ' used' : '')}
                   onMouseEnter={() => active.has(z.name) && onFocus(`${z.name}|`)} onMouseLeave={() => onFocus(null)} />
        )
      })}
      {data.points.map(([x, y, ab, zone], i) => {
        const dim = focus && !(zone === focusZone && (!focusAbility || ab === focusAbility))
        return <circle key={i} cx={X(x)} cy={Y(y)} r={dim ? 55 : 75} fill={AGENT_COLOR[agentOf[ab]] ?? '#fff'}
                       className={dim ? 'pt dim' : 'pt'} />
      })}
      {zones.zones.filter(z => active.has(z.name)).map(z => {
        const cx = z.points.reduce((a, p) => a + p[0], 0) / z.points.length
        const cy = z.points.reduce((a, p) => a + p[1], 0) / z.points.length
        return <text key={z.name} x={X(cx)} y={Y(cy)} className="zlabel">{z.name}</text>
      })}
    </svg>
  )
}

function RateBar({ row }: { row: DefenseRow }) {
  return (
    <div className="ratebar" title={`95% range ${pct(row.ci[0])}–${pct(row.ci[1])}`}>
      <div className="track">
        <div className="ci" style={{ left: `${row.ci[0] * 100}%`, width: `${(row.ci[1] - row.ci[0]) * 100}%` }} />
        <div className="fill" style={{ width: `${row.rate * 100}%`, background: AGENT_COLOR[row.agent] }} />
        {row.league_rate != null && <div className="league" style={{ left: `${row.league_rate * 100}%` }} />}
      </div>
    </div>
  )
}

function SetupTable({ rows, focus, onFocus }: { rows: DefenseRow[]; focus: string | null; onFocus: (k: string | null) => void }) {
  const [all, setAll] = useState(false)
  const shown = all ? rows : rows.slice(0, 12)
  return (
    <div className="setup-table">
      <table>
        <thead>
          <tr><th>Utility</th><th>Zone</th><th className="num">Rounds</th><th>Rate vs league</th><th>Against the league</th></tr>
        </thead>
        <tbody>
          {shown.map(r => {
            const k = rowKey(r)
            const delta = r.league_rate == null ? null : Math.round((r.rate - r.league_rate) * 100)
            return (
              <tr key={k} className={focus === k ? 'on' : ''} tabIndex={0}
                  onMouseEnter={() => onFocus(k)} onMouseLeave={() => onFocus(null)}
                  onFocus={() => onFocus(k)} onBlur={() => onFocus(null)}>
                <td className="util"><span className="dot" style={{ background: AGENT_COLOR[r.agent] }} />{r.utility}
                  <div className="who">{r.players.join(', ')}</div></td>
                <td>{r.zone}</td>
                <td className="num"><strong>{r.rounds}</strong><span className="of"> of {r.of}</span></td>
                <td>
                  <div className="rate-line">
                    <strong>{pct(r.rate)}</strong>
                    <span className={delta == null ? 'delta' : delta >= 5 ? 'delta up' : delta <= -5 ? 'delta down' : 'delta'}>
                      {delta == null ? 'no league data' : `league ${pct(r.league_rate!)}`}
                    </span>
                  </div>
                  <RateBar row={r} />
                </td>
                <td>{(() => { const p = pattern(r); return <span className={`strength ${p.cls}`} title={p.help}>{p.text}</span> })()}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {rows.length > 12 && <button className="more" onClick={() => setAll(!all)}>
        {all ? 'Show the top 12' : `Show all ${rows.length} rows`}</button>}
    </div>
  )
}

export default function MapView({ teamId, map }: { teamId: string; map: string }) {
  const [team, setTeam] = useState<Team | null>(null)
  const [zones, setZones] = useState<MapZones | null>(null)
  const [data, setData] = useState<Defense | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [f, setF] = useState<DefenseQuery>({ roundType: 'all', period: 'all', roster: 'all' })
  const [focus, setFocus] = useState<string | null>(null)

  useEffect(() => { api.team(teamId).then(setTeam).catch(() => {}) }, [teamId])
  useEffect(() => { mapApi.zones(map).then(setZones).catch(e => setError(String(e))) }, [map])
  useEffect(() => {
    let live = true
    mapApi.defense(teamId, map, f).then(d => live && setData(d)).catch(e => live && setError(String(e)))
    return () => { live = false }
  }, [teamId, map, f])

  const others = team?.maps.map(m => m.map).filter(m => m !== map) ?? []
  return (
    <article className="mapview">
      <nav className="crumbs">
        <a href={`#/team/${encodeURIComponent(teamId)}`}>{team?.name ?? 'Team'}</a>
        {others.length > 0 && <span className="switch">
          {others.slice(0, 8).map(m => <a key={m} href={`#/team/${encodeURIComponent(teamId)}/map/${m}`}>{cap(m)}</a>)}
        </span>}
      </nav>
      <header className="map-head">
        <h1>{cap(map)}</h1>
        <p className="sub">
          {team?.name} on defense.{' '}
          {data && <>{data.rounds} rounds in {data.maps} {data.maps === 1 ? 'map' : 'maps'}
            {data.filters.since && <> since {new Date(data.filters.since).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}</>}.</>}
        </p>
      </header>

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
      </div>

      {error && <p className="note">{error}</p>}
      {data && data.rounds === 0 && <div className="empty-inline">
        <p>No defense rounds match these filters. Try All rounds or All data.</p></div>}
      {data && zones && data.rounds > 0 && <>
        <section className="defense-grid">
          <div className="map-col">
            <TacticalMap zones={zones} data={data} focus={focus} onFocus={setFocus} />
            <p className="agents">
              Sentinels on defense: {data.agents.filter(a => AGENT_COLOR[a.agent]).map(a =>
                <span key={a.agent}><span className="dot" style={{ background: AGENT_COLOR[a.agent] }} />
                  {agentName(a.agent)} {a.rounds} rounds ({a.players})</span>)}
            </p>
          </div>
          <div className="table-col">
            <h2>Setup utility by zone</h2>
            <p className="lede">Placed before {5} seconds into the round. The bar is their rate; the white tick is
              every other {data.circuit === 'GC' ? 'Game Changers' : 'VCT'} team playing the same agent here.</p>
            <SetupTable rows={data.rows} focus={focus} onFocus={setFocus} />
          </div>
        </section>
        {data.setups.length > 0 && (
          <section className="setups">
            <h2>Recurring setups</h2>
            <p className="lede">The same combination of utility, round after round.</p>
            <ul>
              {data.setups.map((s, i) => (
                <li key={i} onMouseEnter={() => setFocus(`${s.items[0].zone}|`)} onMouseLeave={() => setFocus(null)}>
                  <div className="setup-rate"><strong>{pct(s.rate)}</strong><span>{s.rounds} of {data.rounds} rounds</span></div>
                  <ul className="items">
                    {s.items.map(it => <li key={it.ability + it.zone}>
                      <span className="dot" style={{ background: AGENT_COLOR[data.rows.find(r => r.ability === it.ability)?.agent ?? ''] }} />
                      {it.utility} <span className="in">in</span> {it.zone}</li>)}
                  </ul>
                </li>
              ))}
            </ul>
          </section>
        )}
      </>}
    </article>
  )
}
