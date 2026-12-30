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
  fareDaily?: FareDaily | null
  sticker?: StickerData   // only present once it may be shown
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
  byPlace?: Record<string, { pct: number; cap: number; uses: number }> | null   // partners: own terms each
  code: string
  tiers: ("3W" | "4W")[]
  pct: number | null
  cap: number | null
  flat: number | null
  days: number[] | null
  newOnly: boolean
  where: string | null
  uses: string
  ends: string | null   // null = no end date printed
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

export interface StickerSplit {
  n: number
  counts: Record<string, number>
  share: Record<string, number>
}

export interface StickerMonth {
  key: string
  label: string
  name: string
  year: number
  period: string      // "1–22 December 2026" while the month is running
  partial: boolean
  n: number
  counts: Record<string, number> | null   // Phnom Penh; null = nothing collected
  share: Record<string, number> | null
  places: (StickerSplit & { name: string; city: string; ll: [number, number] })[]
  missing: string[]
}

export interface StickerData {
  to: string
  ops: string[]
  months: StickerMonth[]
}

// Daily fare survey, written by fare_compare.py
export type FareByOp = Record<string, number | null>   // null = no fare returned

export interface FarePosition {
  name: string
  "2W": FareByOp
  "3W": FareByOp
  "4W": FareByOp
}

export interface FareChange {
  place: string
  route: string
  vehicle: "2W" | "3W" | "4W"
  op: string
  service: string
  from: number
  to: number
  change: number
}

export interface FareDaily {
  date: string
  time: string
  position: { pp: FarePosition[]; airport: FarePosition[]; province: FarePosition[] }
  source: Partial<Record<"pp" | "province" | "airport", string>>   // spreadsheet behind each table
  changes: { from: string; fromTime: string; message: string[]; items: FareChange[] } | null   // null = first survey
}
