// Shape of docs/data.json, written by build_dashboard.py.

export type Tier = "tuk-tuk" | "car" | "bike" | "all"

export interface Promo {
  offer: string
  name: string
  isCode: boolean
  link: string | null
  tiers: Tier[]
  ends: string | null
  isNew: boolean
  isAd: boolean
  kind: string
  when: string | null
  who: string
  whoLimited: boolean
  date: string
  since: boolean
  sortDate: string
  more: string[]
  scope: "anywhere" | "destination" | "province"
  place: string | null
  startISO: string
  endISO: string
  ended: boolean
  endedOn: string
  month: number | null
  monthHow: string | null
  stripOk: boolean
}

export interface Operator {
  name: string
  color: string
  logo: string | null
  note: string | null
  promos: Promo[]
}

export interface StripCell {
  op: string
  value: number
  code: string
  how: string
}

export interface DashboardData {
  build: string
  updated: string
  latestPost: string
  running: number
  strip: { cells: StripCell[]; note: string }
  operators: Operator[]
  today: string
  historyFrom: string
  kinds: { key: string; label: string }[]
  footer: string
  map: MapData
  fare: FareData
  bike: BikeData
}

export interface FareCell {
  service: string
  full: string
  kind: "3W" | "4W"
  min: number | null
  fee: number
  n: number
  base: number
  perKm: number
}

export interface FareBlock {
  code: string
  name: string
  km: [number, number]
  routes: number
  baseOk: boolean
  lists: Record<string, FareCell[]>
  quotes: { op: string; service: string; route: string; km: number; fare: number }[]
}

export interface FareData {
  date: string
  fee: number
  operators: string[]
  sections: { key: string; name: string; blocks: FareBlock[] }[]
}

export interface MapRule {
  op: string
  caps?: Record<string, number> | null
  code: string
  tiers: ("3W" | "4W")[]
  pct: number | null
  cap: number | null
  flat: number | null
  days: number[] | null
  newOnly: boolean
  where: string | null
  uses: string
  ends: string
}

export interface MapLine {
  op: string
  active: boolean
  text: string
}

export interface MapData {
  fares: Record<"3W" | "4W", Record<string, { base: number; perKm: number; src: string }>> & { km: [number, number] }
  rules: MapRule[]
  places: { name: string; ll: [number, number]; kind: string | null; province: boolean; active: boolean; op: string; lines: MapLine[] }[]
  provinces: { name: string; ll: [number, number]; active: boolean; op: string; promos: MapLine[] }[]
  unmapped: string[]
  unplaced: string[]
}

export interface DateRange {
  from: string
  to: string
}

export interface BikeData {
  date: string
  zones: { cols: string[]; rows: { op: string; cells: ("yes" | "no" | "nc" | "some")[]; note: string; link?: string }[] }
  blocks: {
    code: string
    name: string
    baseOk: boolean
    rows: { op: string; key: string; service: string; fee: number; time: string; min: number | null; base: number; perKm: number; r2: number; n: number }[]
    cols: { key: string; op: string }[]
    fitTime: string
    quotes: ({ time: string; km: number } & Record<string, number | string>)[]
  }[]
  map: MapData
}
