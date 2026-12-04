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

export interface Gap {
  op: string
  logo: string | null
  color: string
  name: string
  ended: string
}

export interface DashboardData {
  build: string
  updated: string
  latestPost: string
  running: number
  strip: { cells: StripCell[]; note: string }
  operators: Operator[]
  gaps: Gap[]
  footer: string
}
