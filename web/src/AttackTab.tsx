import { useMemo, useState } from 'react'
import type { Attack, MapZones } from './api'
import { agentName, MapCanvas, Pattern, pct, RateBar, secs, Segmented, StatCard } from './mapkit'

export const SITE_COLOR: Record<string, string> = { A: '#35b3ee', B: '#f2c94c', C: '#b892f5' }
const WON = '#4cc3b5', LOST = '#e8566c'

export default function AttackTab({ zones, data }: { zones: MapZones; data: Attack }) {
  const [layer, setLayer] = useState<'plants' | 'openings'>('plants')
  const [focusZone, setFocusZone] = useState<string | null>(null)
  const openingZones = useMemo(() => new Set(data.openings.zones.map(z => z.zone)), [data])
  const siteZones = useMemo(() => new Set(zones.zones.filter(z => / Site$/.test(z.name)).map(z => z.name)), [zones])
  const o = data.openings

  return (
    <>
      <section className="stats">
        <StatCard label="Rounds won on attack" r={data.round_win} />
        <StatCard label="Rounds with a plant" r={data.plant_rate} />
        <StatCard label="Won after planting" r={data.post_plant} />
        <StatCard label="Opening duels won" r={o.won}
                  note={`First kill at ${secs(o.median_t)} on average (league ${secs(o.league_median_t)}).`} />
      </section>

      <section className="tab-grid">
        <div className="map-col">
          <Segmented label="Map layer" value={layer} onChange={setLayer}
                     options={[['plants', 'Plants'], ['openings', 'Opening duels']]} />
          <MapCanvas zones={zones} labelled={layer === 'plants' ? siteZones : openingZones}
                     focusZone={focusZone} onZone={setFocusZone}
                     label={layer === 'plants' ? `${data.points.plants.length} spike plants` : `${data.points.openings.length} opening duels`}>
            {({ X, Y }) => layer === 'plants'
              ? data.points.plants.map(([x, y, site], i) =>
                <circle key={i} cx={X(x)} cy={Y(y)} r={70} fill={SITE_COLOR[site ?? ''] ?? '#e9eff5'} className="pt" />)
              : data.points.openings.map(([x, y, won], i) => won
                ? <circle key={i} cx={X(x)} cy={Y(y)} r={70} fill={WON} className="pt" />
                : <path key={i} d={`M${X(x) - 70},${Y(y) - 70}l140,140m0,-140l-140,140`} stroke={LOST} strokeWidth={34} />)}
          </MapCanvas>
          <p className="legend-line">
            {layer === 'plants'
              ? data.sites.map(s => <span key={s.site}><span className="dot" style={{ background: SITE_COLOR[s.site] }} />{s.site} site</span>)
              : <><span><span className="dot" style={{ background: WON }} />Opening kill won</span>
                <span><span className="xmark">×</span>Opening death</span>
                <span>Marks sit where their player stood.</span></>}
          </p>
        </div>

        <div className="table-col">
          <h2>Where they hit</h2>
          <p className="lede">Share of their plants on each site. The white tick is every other {data.circuit === 'GC' ? 'Game Changers' : 'VCT'} team on this map.</p>
          <div className="data-table">
            <table>
              <thead><tr><th>Site</th><th className="num">Plants</th><th>Share vs league</th><th>Against the league</th><th className="num">Won after</th><th className="num">Plant time</th></tr></thead>
              <tbody>
                {data.sites.map(s => (
                  <tr key={s.site}>
                    <td><span className="dot" style={{ background: SITE_COLOR[s.site] }} />{s.site}</td>
                    <td className="num"><strong>{s.share.k}</strong><span className="of"> of {s.share.n}</span></td>
                    <td><div className="rate-line"><strong>{pct(s.share.rate)}</strong><span className="delta">league {pct(s.share.league)}</span></div>
                      <RateBar r={s.share} color={SITE_COLOR[s.site]} /></td>
                    <td><Pattern r={s.share} /></td>
                    <td className="num">{pct(s.won_after_plant.rate)}<span className="of"> of {s.won_after_plant.n}</span></td>
                    <td className="num">{secs(s.median_t)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2 className="h-gap">How fast</h2>
          <p className="lede">When the spike goes down, seconds into the round. Their median plant: {secs(data.plant_median_t)} (league {secs(data.league_plant_median_t)}).</p>
          <div className="data-table">
            <table>
              <thead><tr><th>Plant time</th><th className="num">Plants</th><th>Share vs league</th><th>Against the league</th></tr></thead>
              <tbody>
                {data.pace.map(p => (
                  <tr key={p.pace}>
                    <td>{p.label}</td>
                    <td className="num"><strong>{p.share.k}</strong><span className="of"> of {p.share.n}</span></td>
                    <td><div className="rate-line"><strong>{pct(p.share.rate)}</strong><span className="delta">league {pct(p.share.league)}</span></div>
                      <RateBar r={p.share} color="#e9eff5" /></td>
                    <td><Pattern r={p.share} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="two-col">
        <div>
          <h2>Opening duels by zone</h2>
          <p className="lede">Where their attacker was when the round's first kill happened, and how often they won it.</p>
          <div className="data-table">
            <table>
              <thead><tr><th>Zone</th><th className="num">Won</th><th>Rate vs league</th><th>Against the league</th></tr></thead>
              <tbody>
                {o.zones.map(z => (
                  <tr key={z.zone} onMouseEnter={() => { setLayer('openings'); setFocusZone(z.zone) }} onMouseLeave={() => setFocusZone(null)}>
                    <td className="nowrap">{z.zone}</td>
                    <td className="num"><strong>{z.k}</strong><span className="of"> of {z.n}</span></td>
                    <td><div className="rate-line"><strong>{pct(z.rate)}</strong></div><RateBar r={z} color={WON} /></td>
                    <td><Pattern r={z} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div>
          <h2>Who takes the first duel</h2>
          <p className="lede">Each player's opening duels on attack: first kills taken and first deaths.</p>
          <div className="data-table">
            <table>
              <thead><tr><th>Player</th><th className="num">Won</th><th>Rate vs league</th><th>Against the league</th></tr></thead>
              <tbody>
                {o.players.map(p => (
                  <tr key={p.player}>
                    <td className="nowrap"><strong>{p.player}</strong><div className="who">{agentName(p.agent)}</div></td>
                    <td className="num"><strong>{p.k}</strong><span className="of"> of {p.n}</span></td>
                    <td><div className="rate-line"><strong>{pct(p.rate)}</strong></div><RateBar r={p} color={WON} /></td>
                    <td><Pattern r={p} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </>
  )
}
