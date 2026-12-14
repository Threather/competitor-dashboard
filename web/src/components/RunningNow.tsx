import { useMemo, useState } from "react"
import { Button } from "@/components/ui/button"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, DateRange } from "@/types"
import { DateFilter, overlaps } from "./DateFilter"
import { OperatorLists, type TierFilter } from "./OperatorLists"
import { SavingStrip } from "./SavingStrip"
import { TypeMatrix } from "./TypeMatrix"

// Running now + Old promotions, sharing one date filter, tier filter and details toggle.
export function RunningNow({ data, only }: { data: DashboardData; only?: TierFilter }) {
  const [tier, setTier] = useState<TierFilter>(only ?? "all")
  const [kind, setKind] = useState("all")
  const [showDetails, setShowDetails] = useState(false)
  const [range, setRange] = useState<DateRange | null>(null)
  const [showOld, setShowOld] = useState(false)

  const fits = (p: { tiers: string[] }) => !only || p.tiers.includes(only) || p.tiers.includes("all")
  const count = (ended: boolean) =>
    data.operators.reduce((n, o) => n + o.promos.filter((p) => p.ended === ended && overlaps(p, range) && fits(p)).length, 0)
  const running = count(false)
  const old = count(true)
  const inRange = running + old

  // Old promotions: most recently ended first.
  const byEnd = useMemo(
    () => data.operators.map((o) => ({ ...o, promos: [...o.promos].sort((a, b) => b.endISO.localeCompare(a.endISO)) })),
    [data],
  )
  const fmt = (iso: string) =>
    new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" })

  return (
    <section className="mt-11">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {!only && <DateFilter range={range} onChange={setRange} today={data.today} historyFrom={data.historyFrom} />}
        {!only && <ToggleGroup type="single" value={tier} onValueChange={(v) => v && setTier(v as TierFilter)} size="sm">
          <ToggleGroupItem value="all">All</ToggleGroupItem>
          <ToggleGroupItem value="tuk-tuk">Tuk-tuk</ToggleGroupItem>
          <ToggleGroupItem value="car">Car</ToggleGroupItem>
          <ToggleGroupItem value="bike">Bike</ToggleGroupItem>
        </ToggleGroup>}
      </div>

      <div className="mt-8 flex flex-wrap items-start gap-x-14 gap-y-8">
        {!only && <TypeMatrix operators={data.operators} kinds={data.kinds} kind={kind} onKind={setKind}
          pick={(p) => (range ? overlaps(p, range) : !p.ended) && (tier === "all" || p.tiers.includes(tier) || p.tiers.includes("all"))} />}

        <SavingStrip operators={data.operators} tier={tier} range={range} />
      </div>

      <div className="mt-11 mb-3 flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-[13px] font-medium text-muted-foreground">
          {range ? (
            <>
              Running {fmt(range.from)} – {fmt(range.to)} · {inRange}
              {old > 0 && <span className="font-normal"> · {old} have ended since (dimmed)</span>}
            </>
          ) : (
            <>Running now · {running}</>
          )}
        </h2>
        <Button variant="outline" size="sm" className="text-xs" onClick={() => setShowDetails(!showDetails)}>
          {showDetails ? "Hide details" : "Show details"}
        </Button>
      </div>
      <OperatorLists
        operators={data.operators}
        // with dates picked: everything that ran in the period, live or ended, in one list
        pick={(p) => (range ? overlaps(p, range) : !p.ended)}
        tier={tier}
        kinds={data.kinds}
        kind={kind}
        showDetails={showDetails}
        empty={kind === "all" ? "Nothing running" : "None of this type"}
      />

      {!range && (<div className="mt-10">
        <Button variant="outline" size="sm" className="text-xs" onClick={() => setShowOld(!showOld)}>
          {showOld ? "Hide old promotions" : `Old promotions · ${old}`}
        </Button>
        {showOld && (
          <div className="mt-4">
            <p className="mb-3 text-[13px] text-muted-foreground">
              Ended since {fmt(data.historyFrom)}. These are no longer available.
              Pick dates above to see everything that ran in a period.
            </p>
            <OperatorLists
              operators={byEnd}
              pick={(p) => p.ended}
              tier={tier}
              kinds={data.kinds}
              kind={kind}
              showDetails={showDetails}
              empty="None ended"
            />
          </div>
        )}
      </div>)}
    </section>
  )
}
