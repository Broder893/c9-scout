import type { ReactNode } from 'react'
import type { MapZones, Rate } from './api'

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
export const pct = (v: number | null | undefined) => (v == null ? '–' : `${Math.round(v * 100)}%`)
export const secs = (v: number | null | undefined) => (v == null ? '–' : `${Math.round(v)} s`)
export const agentName = (a: string | null | undefined) => (!a ? '' : a === 'kay/o' ? 'KAY/O' : cap(a))

/** How a coach should read a rate: direction against the league, and how sure we are.
 * cls carries the strength and, for a real difference, the direction (up / down) used for colour. */
export function pattern(r: Pick<Rate, 'k' | 'n' | 'rate' | 'ci' | 'league' | 'strength'>): { text: string; cls: string; help: string } {
  if (!r.n || r.rate == null) return { text: 'No rounds', cls: 's-weak', help: 'No rounds match the filters' }
  const differs = r.league != null && (r.league < r.ci[0] || r.league > r.ci[1])
  const up = r.league != null && r.rate > r.league
  const dir = up ? 'Above' : 'Below'
  const way = up ? ' up' : ' down'
  const range = `95% range ${pct(r.ci[0])}–${pct(r.ci[1])}`
  if (r.league == null) return { text: r.n < 10 ? 'Few rounds' : 'No league data', cls: 's-weak', help: range }
  if (r.strength === 'strong') return { text: `${dir} league`, cls: 's-strong' + way, help: `${r.n} rounds, clearly ${dir.toLowerCase()} the league (${range})` }
  if (r.strength === 'medium' && differs) return { text: `Leans ${dir.toLowerCase()}`, cls: 's-medium' + way, help: `${r.n} rounds, ${range}: more games would confirm it` }
  if (r.strength === 'medium') return { text: 'Typical', cls: 's-typical', help: `${r.n} rounds, in line with the league (${range})` }
  if (r.n >= 10) return { text: 'Too close to call', cls: 's-weak', help: `${r.n} rounds, not clearly different from the league (${range})` }
  return { text: 'Few rounds', cls: 's-weak', help: `Only ${r.n} rounds: too few to rely on` }
}

export function Pattern({ r }: { r: Rate }) {
  const p = pattern(r)
  return <span className={`strength ${p.cls}`} title={p.help}>{p.text}</span>
}

/** Placeholder blocks while a tab loads, shaped like the content that is coming. */
export function Skeleton({ kind }: { kind: 'tab' | 'dossier' }) {
  return (
    <div className={`skeleton skeleton-${kind}`} aria-busy="true" aria-label="Loading">
      {kind === 'tab' ? <><div className="sk-map" /><div className="sk-rows">{Array.from({ length: 7 }, (_, i) => <span key={i} />)}</div></>
        : <><div className="sk-title" /><div className="sk-cards">{Array.from({ length: 5 }, (_, i) => <span key={i} />)}</div>
          <div className="sk-rows">{Array.from({ length: 6 }, (_, i) => <span key={i} />)}</div></>}
    </div>
  )
}

export function RateBar({ r, color }: { r: Rate; color: string }) {
  if (r.rate == null) return null
  return (
    <div className="ratebar" title={`95% range ${pct(r.ci[0])}–${pct(r.ci[1])}`}>
      <div className="track">
        <div className="ci" style={{ left: `${r.ci[0] * 100}%`, width: `${(r.ci[1] - r.ci[0]) * 100}%` }} />
        <div className="fill" style={{ width: `${r.rate * 100}%`, background: color }} />
        {r.league != null && <div className="league" style={{ left: `${r.league * 100}%` }} />}
      </div>
    </div>
  )
}

/** A headline number: their rate, its sample, the league, and the verdict. */
export function StatCard({ label, r, note }: { label: string; r: Rate; note?: string }) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{pct(r.rate)}</div>
      <div className="stat-sample">{r.k} of {r.n}{r.league != null && <>, league {pct(r.league)}</>}</div>
      <Pattern r={r} />
      {note && <p className="stat-note">{note}</p>}
    </div>
  )
}

export function Segmented<T extends string>({ value, options, label, onChange }:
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

export type Coord = { X: (x: number) => number; Y: (y: number) => number }

/** The map background with its callout zones; children draw marks in game coordinates through X and Y. */
export function MapCanvas({ zones, label, labelled, focusZone, onZone, children }: {
  zones: MapZones; label: string; labelled?: Set<string>; focusZone?: string | null
  onZone?: (z: string | null) => void; children: (c: Coord) => ReactNode
}) {
  const [x0, x1, y0, y1] = zones.extent
  const W = x1 - x0, H = y1 - y0
  const c: Coord = { X: x => x - x0, Y: y => y1 - y }
  const callouts = zones.zones.filter(z => z.kind === 'callout')
  return (
    <svg className="tmap" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <image href={`/api/maps/${zones.map}/background.png`} x={0} y={0} width={W} height={H} />
      {callouts.map(z => (
        <polygon key={z.name} points={z.points.map(([x, y]) => `${c.X(x)},${c.Y(y)}`).join(' ')}
                 className={'zone' + (z.name === focusZone ? ' on' : '') + (labelled?.has(z.name) ? ' used' : '')}
                 onMouseEnter={() => onZone?.(labelled?.has(z.name) ? z.name : null)} onMouseLeave={() => onZone?.(null)} />
      ))}
      {children(c)}
      {callouts.filter(z => labelled?.has(z.name)).map(z => {
        const cx = z.points.reduce((a, p) => a + p[0], 0) / z.points.length
        const cy = z.points.reduce((a, p) => a + p[1], 0) / z.points.length
        return <text key={z.name} x={c.X(cx)} y={c.Y(cy)} className="zlabel">{z.name}</text>
      })}
    </svg>
  )
}
