export type Circuit = 'VCT' | 'GC'

export interface TeamRow {
  team_id: string
  name: string
  other_names: string | null
  circuit: Circuit
  maps: number
  last_played: string
}

export interface MapRow {
  map: string
  maps_played: number
  maps_won: number | null
  atk_round_win: number | null
  def_round_win: number | null
  atk_rounds: number
  def_rounds: number
  last_played: string
}

export interface Team {
  team_id: string
  name: string
  other_names: string | null
  latest: { game_id: string; date: string; map: string; event: string } | null
  roster: { player_id: string; player_name: string; character_name: string }[]
  maps: MapRow[]
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`${res.status} on ${path}`)
  return res.json() as Promise<T>
}

export const api = {
  teams: () => get<TeamRow[]>('/api/teams'),
  team: (id: string) => get<Team>(`/api/teams/${encodeURIComponent(id)}`),
}

export type RoundType = 'pistol' | 'eco' | 'force' | 'full'
export type Strength = 'strong' | 'medium' | 'weak'

export interface Zone { name: string; kind: string; op_style?: string; points: [number, number][] }
export interface MapZones { map: string; extent: [number, number, number, number]; zones: Zone[] }

export interface DefenseRow {
  zone: string; ability: string; utility: string; agent: string; thrown: boolean
  rounds: number; of: number; rate: number; ci: [number, number]
  league_rate: number | null; league_rounds: number; strength: Strength
  players: string[]; median_t: number | null
}
export interface Defense {
  rounds: number; maps: number; circuit: string
  agents: { agent: string; rounds: number; maps: number; players: string }[]
  rows: DefenseRow[]
  setups: { items: { utility: string; ability: string; zone: string }[]; rounds: number; rate: number }[]
  points: [number, number, string, string][]
  filters: { round_type: RoundType[]; period: string; roster: string; since: string | null }
}
export interface DefenseQuery { roundType: RoundType | 'all'; period: 'all' | '6m'; roster: 'all' | 'current' }

export const mapApi = {
  zones: (map: string) => get<MapZones>(`/api/maps/${map}/zones`),
  defense: (team: string, map: string, f: DefenseQuery) => {
    const p = new URLSearchParams({ period: f.period, roster: f.roster })
    if (f.roundType !== 'all') p.append('round_type', f.roundType)
    return get<Defense>(`/api/teams/${encodeURIComponent(team)}/maps/${map}/defense?${p}`)
  },
}

export interface Rate { k: number; n: number; rate: number | null; ci: [number, number]; league: number | null; strength: Strength }

export interface Attack {
  rounds: number; maps: number; circuit: string
  round_win: Rate; plant_rate: Rate; post_plant: Rate
  sites: { site: string; share: Rate; won_after_plant: Rate; median_t: number | null }[]
  pace: { pace: string; label: string; share: Rate }[]
  plant_median_t: number | null; league_plant_median_t: number | null
  openings: {
    won: Rate; median_t: number | null; league_median_t: number | null
    zones: (Rate & { zone: string })[]
    players: (Rate & { player: string; agent: string | null })[]
  }
  points: { plants: [number, number, string | null, number | null][]; openings: [number, number, boolean, number | null][] }
  filters: Defense['filters']
}

export interface OperatorSide {
  rounds: number; maps: number; circuit: string
  op_rounds: Rate
  holders: { player: string; rounds: number; agent: string }[]
  shifts: { maps_with_op: number; maps_shared: number }
  kills: { total: number; rounds_with_kill: number; median_t: number | null; league_median_t: number | null; first: Rate; aggressive: Rate | null }
  lost: Rate
  zones: { zone: string; kills: number; first_kills: number; median_t: number | null; style: string | null }[]
  death_zones: { zone: string; deaths: number }[]
  timing: { label: string; team: number; league: number; team_kills: number }[]
  points: { kills: [number, number, number, number, number | null, boolean][]; deaths: [number, number, number | null][] }
}
export interface Operator { defense: OperatorSide; attack: OperatorSide; filters: Defense['filters'] }

function tabQuery(f: DefenseQuery) {
  const p = new URLSearchParams({ period: f.period, roster: f.roster })
  if (f.roundType !== 'all') p.append('round_type', f.roundType)
  return p
}
export const tabApi = {
  attack: (team: string, map: string, f: DefenseQuery) =>
    get<Attack>(`/api/teams/${encodeURIComponent(team)}/maps/${map}/attack?${tabQuery(f)}`),
  operator: (team: string, map: string, f: DefenseQuery) =>
    get<Operator>(`/api/teams/${encodeURIComponent(team)}/maps/${map}/operator?${tabQuery(f)}`),
}

export interface Tendency {
  metric: string; tab: 'defense' | 'attack' | 'operator'
  k: number; n: number; rate: number; league: number; ci: [number, number]
  direction: 'above' | 'below'; differs: boolean; z: number; text: string
  facts: Record<string, string>
}
export interface Summary {
  rounds: number; defense_rounds: number; attack_rounds: number; maps: number; circuit: string
  checked: number; tendencies: Tendency[]; more: Tendency[]
  antistrat: { rule: string; reviewed: boolean; advice: string; because: Tendency }[]
  filters: Defense['filters']
}
export const summaryApi = {
  get: (team: string, map: string, f: DefenseQuery) =>
    get<Summary>(`/api/teams/${encodeURIComponent(team)}/maps/${map}/summary?${tabQuery(f)}`),
}

export interface Readability {
  team_id: string
  maps: { map: string; maps_played: number; rounds: number; habits: number
    top: { text: string; k: number; n: number; rate: number; league: number; tab: string; direction: string }[] }[]
}
export const readabilityApi = {
  get: (team: string) => get<Readability>(`/api/teams/${encodeURIComponent(team)}/readability`),
}
