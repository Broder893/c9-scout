import { useMemo, useState } from 'react'
import type { Defense, DefenseRow, MapZones, Rate } from './api'
import { agentName, MapCanvas, Pattern, pct, RateBar } from './mapkit'

export const AGENT_COLOR: Record<string, string> = {
  vyse: '#b892f5', killjoy: '#f2c94c', cypher: '#e4dccb', chamber: '#d9a066',
  deadlock: '#8fd3e8', veto: '#f2918a', sage: '#7ed8b2',
}
const rowKey = (r: { zone: string; ability: string }) => `${r.zone}|${r.ability}`
const asRate = (r: DefenseRow): Rate => ({ k: r.rounds, n: r.of, rate: r.rate, ci: r.ci, league: r.league_rate, strength: r.strength })

function SetupTable({ rows, focus, onFocus }: { rows: DefenseRow[]; focus: string | null; onFocus: (k: string | null) => void }) {
  const [all, setAll] = useState(false)
  const shown = all ? rows : rows.slice(0, 12)
  return (
    <div className="data-table">
      <table>
        <thead>
          <tr><th>Utility</th><th>Zone</th><th className="num">Rounds</th><th>Rate vs league</th><th>Against the league</th></tr>
        </thead>
        <tbody>
          {shown.map(r => {
            const k = rowKey(r)
            return (
              <tr key={k} className={focus === k ? 'on' : ''} tabIndex={0}
                  onMouseEnter={() => onFocus(k)} onMouseLeave={() => onFocus(null)}
                  onFocus={() => onFocus(k)} onBlur={() => onFocus(null)}>
                <td className="nowrap"><span className="dot" style={{ background: AGENT_COLOR[r.agent] }} />{r.utility}
                  <div className="who">{r.players.join(', ')}</div></td>
                <td className="nowrap">{r.thrown && <span className="thrown">thrown from</span>}{r.zone}</td>
                <td className="num"><strong>{r.rounds}</strong><span className="of"> of {r.of}</span></td>
                <td>
                  <div className="rate-line"><strong>{pct(r.rate)}</strong>
                    <span className="delta">{r.league_rate == null ? 'no league data' : `league ${pct(r.league_rate)}`}</span></div>
                  <RateBar r={asRate(r)} color={AGENT_COLOR[r.agent]} />
                </td>
                <td><Pattern r={asRate(r)} /></td>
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

export default function DefenseTab({ zones, data }: { zones: MapZones; data: Defense }) {
  const [focus, setFocus] = useState<string | null>(null)
  const agentOf = useMemo(() => Object.fromEntries(data.rows.map(r => [r.ability, r.agent])), [data])
  const used = useMemo(() => new Set(data.rows.map(r => r.zone)), [data])
  const [focusZone, focusAbility] = focus ? focus.split('|') : [null, null]
  return (
    <>
      <section className="tab-grid">
        <div className="map-col">
          <MapCanvas zones={zones} labelled={used} focusZone={focusZone}
                     onZone={z => setFocus(z ? `${z}|` : null)}
                     label={`${zones.map}: ${data.points.length} setup utility placements`}>
            {({ X, Y }) => data.points.map(([x, y, ab, zone], i) => {
              const dim = focus && !(zone === focusZone && (!focusAbility || ab === focusAbility))
              return <circle key={i} cx={X(x)} cy={Y(y)} r={dim ? 55 : 75} fill={AGENT_COLOR[agentOf[ab]] ?? '#fff'}
                             className={dim ? 'pt dim' : 'pt'} />
            })}
          </MapCanvas>
          <p className="legend-line">
            Sentinels on defense: {data.agents.filter(a => AGENT_COLOR[a.agent]).map(a =>
              <span key={a.agent}><span className="dot" style={{ background: AGENT_COLOR[a.agent] }} />
                {agentName(a.agent)} {a.rounds} rounds ({a.players})</span>)}
          </p>
        </div>
        <div className="table-col">
          <h2>Setup utility by zone</h2>
          <p className="lede">Placed before 5 seconds into the round. The bar is their rate; the white tick is
            every other {data.circuit === 'GC' ? 'Game Changers' : 'VCT'} team playing the same agent here.
            Thrown utility (razorvine, nanoswarm, gravnet, cage) is placed where it was thrown from: it lands further on.</p>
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
                    <span className="dot" style={{ background: AGENT_COLOR[agentOf[it.ability]] }} />
                    {it.utility} <span className="in">in</span> {it.zone}</li>)}
                </ul>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}
