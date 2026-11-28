import { useMemo, useState } from 'react'
import type { MapZones, Operator } from './api'
import { agentName, MapCanvas, pct, secs, Segmented, StatCard } from './mapkit'

const EARLY = '#f2c94c', MID = '#35b3ee', LATE = '#b892f5'
const timeColor = (t: number | null) => (t == null ? '#e9eff5' : t < 20 ? EARLY : t < 50 ? MID : LATE)

export default function OperatorTab({ zones, data }: { zones: MapZones; data: Operator }) {
  const [side, setSide] = useState<'defense' | 'attack'>('defense')
  const s = data[side]
  const [focusZone, setFocusZone] = useState<string | null>(null)
  const used = useMemo(() => new Set(s.rounds ? s.zones.map(z => z.zone) : []), [s])
  const maxShare = s.rounds ? Math.max(0.01, ...s.timing.flatMap(b => [b.team, b.league])) : 1

  return (
    <>
      <Segmented label="Side" value={side} onChange={setSide} options={[['defense', 'On defense'], ['attack', 'On attack']]} />
      {!s.rounds ? <p className="empty-inline">No {side} rounds match these filters.</p> : <>
        <section className="stats">
          <StatCard label="Rounds with an Operator" r={s.op_rounds}
                    note={s.holders.length ? `Held by ${s.holders.slice(0, 3).map(h => `${h.player} (${h.rounds})`).join(', ')}.` : 'They never bought it.'} />
          <StatCard label="Op kills that open the round" r={s.kills.first}
                    note={`${s.kills.total} Op kills in ${s.kills.rounds_with_kill} rounds, median ${secs(s.kills.median_t)} (league ${secs(s.kills.league_median_t)}).`} />
          {side === 'defense' && s.kills.aggressive &&
            <StatCard label="Op kills from aggressive angles" r={s.kills.aggressive}
                      note="Aggressive = the sniper stood past the site, in attacker space." />}
          <StatCard label="Rounds the Op holder dies" r={s.lost} note="A lost Op is a free 4,700 credits for the other side." />
        </section>

        <section className="tab-grid">
          <div className="map-col">
            <MapCanvas zones={zones} labelled={used} focusZone={focusZone} onZone={setFocusZone}
                       label={`${s.points.kills.length} Operator kills and ${s.points.deaths.length} Operator deaths on ${side}`}>
              {({ X, Y }) => <>
                {s.points.kills.map(([x, y, vx, vy], i) =>
                  <line key={`l${i}`} x1={X(x)} y1={Y(y)} x2={X(vx)} y2={Y(vy)} className="shot" />)}
                {s.points.kills.map(([x, y, , , t], i) =>
                  <circle key={`k${i}`} cx={X(x)} cy={Y(y)} r={100} fill={timeColor(t)} className="pt" />)}
                {s.points.deaths.map(([x, y], i) =>
                  <path key={`d${i}`} d={`M${X(x)},${Y(y) + 95}l-95,-165h190z`} className="death" />)}
              </>}
            </MapCanvas>
            <p className="legend-line">
              <span><span className="dot" style={{ background: EARLY }} />Kill before 20 s</span>
              <span><span className="dot" style={{ background: MID }} />20–50 s</span>
              <span><span className="dot" style={{ background: LATE }} />After 50 s</span>
              <span><span className="tri">▼</span>Op holder died</span>
              <span>Lines run from the sniper to the victim.</span>
            </p>
          </div>

          <div className="table-col">
            <h2>Where the Op kills from</h2>
            <p className="lede">Zone where the sniper stood.{side === 'defense' && ' Style comes from your zone review: aggressive or passive.'}</p>
            <div className="data-table">
              <table>
                <thead><tr><th>Zone</th>{side === 'defense' && <th>Style</th>}<th className="num">Kills</th><th className="num">Opening</th><th className="num">Median time</th></tr></thead>
                <tbody>
                  {s.zones.map(z => (
                    <tr key={z.zone} onMouseEnter={() => setFocusZone(z.zone)} onMouseLeave={() => setFocusZone(null)}>
                      <td className="nowrap">{z.zone}</td>
                      {side === 'defense' && <td className="muted">{z.style ?? '–'}</td>}
                      <td className="num"><strong>{z.kills}</strong></td>
                      <td className="num">{z.first_kills}</td>
                      <td className="num">{secs(z.median_t)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h2 className="h-gap">When the Op kills</h2>
            <p className="lede">Share of their Op kills in each window, against every other team's Op kills here.</p>
            <div className="timing">
              {s.timing.map(b => (
                <div key={b.label} className="trow">
                  <span className="tlabel">{b.label}</span>
                  <div className="tbars">
                    <div className="tbar team" style={{ width: `${(b.team / maxShare) * 100}%` }} />
                    <div className="tbar league" style={{ width: `${(b.league / maxShare) * 100}%` }} />
                  </div>
                  <span className="tval">{pct(b.team)} <span className="of">({b.team_kills})</span></span>
                  <span className="tval of">league {pct(b.league)}</span>
                </div>
              ))}
            </div>

            <h2 className="h-gap">Who holds it</h2>
            <ul className="holders">
              {s.holders.map(h => <li key={h.player}><strong>{h.player}</strong> <span className="muted">{agentName(h.agent)}</span>
                <span className="num">{h.rounds} {h.rounds === 1 ? 'round' : 'rounds'}</span></li>)}
            </ul>
            <p className="lede">
              {s.shifts.maps_with_op === 0 ? 'No Op in this sample.'
                : s.shifts.maps_shared === 0 ? `One player keeps it: never shared within a map (${s.shifts.maps_with_op} maps with an Op).`
                  : `The Op changed hands within the map in ${s.shifts.maps_shared} of ${s.shifts.maps_with_op} maps.`}
              {s.death_zones.length > 0 && <> Op holders die most in {s.death_zones.slice(0, 3).map(d => `${d.zone} (${d.deaths})`).join(', ')}.</>}
            </p>
          </div>
        </section>
      </>}
    </>
  )
}
