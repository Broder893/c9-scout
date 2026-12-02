import { useEffect, useState } from 'react'
import type { DefenseQuery, RoundType } from './api'

export type Tab = 'summary' | 'defense' | 'attack' | 'operator'
export interface Route { team: string | null; map: string | null; tab: Tab; f: DefenseQuery }

const ROUND_TYPES: RoundType[] = ['pistol', 'eco', 'force', 'full']
export const DEFAULT_FILTERS: DefenseQuery = { roundType: 'all', period: 'all', roster: 'all' }

/** Hash routes: #/team/<id>[/map/<map>[/<tab>]][?rt=eco&p=6m&r=current]. Filters live in the URL so a
 * reload, the back button, a map switch or a shared link keeps them. */
export function parseHash(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#/, '').split('?')
  const m = path.match(/^\/team\/([^/]+)(?:\/map\/([a-z]+)(?:\/(summary|defense|attack|operator))?)?\/?$/)
  const p = new URLSearchParams(query)
  const rt = p.get('rt') as RoundType | null
  return {
    team: m ? decodeURIComponent(m[1]) : null,
    map: m?.[2] ?? null,
    tab: (m?.[3] as Tab) ?? 'summary',
    f: {
      roundType: rt && ROUND_TYPES.includes(rt) ? rt : 'all',
      period: p.get('p') === '6m' ? '6m' : 'all',
      roster: p.get('r') === 'current' ? 'current' : 'all',
    },
  }
}

export function queryOf(f: DefenseQuery) {
  const p = new URLSearchParams()
  if (f.roundType !== 'all') p.set('rt', f.roundType)
  if (f.period !== 'all') p.set('p', f.period)
  if (f.roster !== 'all') p.set('r', f.roster)
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const teamHref = (team: string) => `#/team/${encodeURIComponent(team)}`
export const mapHref = (team: string, map: string, tab: Tab = 'summary', f: DefenseQuery = DEFAULT_FILTERS) =>
  `${teamHref(team)}/map/${map}/${tab}${queryOf(f)}`

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseHash(location.hash))
  useEffect(() => {
    let last = location.hash.split('?')[0]
    const on = () => {
      const path = location.hash.split('?')[0]
      setRoute(parseHash(location.hash))
      if (path !== last) window.scrollTo(0, 0)  // a new page starts at the top; a filter change keeps the scroll
      last = path
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return route
}
