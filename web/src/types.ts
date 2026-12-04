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
  footer: string
}

export interface DateRange {
  from: string
  to: string
}
