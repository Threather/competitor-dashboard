import { useState } from "react"
import { Button } from "@/components/ui/button"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, Tier } from "@/types"
import { OperatorMark } from "./OperatorMark"
import { ListHeader, PromoRow } from "./PromoRow"

type Filter = "all" | Exclude<Tier, "all">

export function RunningNow({ data }: { data: DashboardData }) {
  const [tier, setTier] = useState<Filter>("all")
  const [showDate, setShowDate] = useState(false)
  const [tab, setTab] = useState(data.operators[0]?.name)

  const match = (tiers: Tier[]) => tier === "all" || tiers.includes(tier) || tiers.includes("all")

  return (
    <section className="mt-11">
      <Button variant="outline" size="sm" className="text-xs" onClick={() => setShowDate(!showDate)}>
        {showDate ? "Hide post dates" : "Show post dates"}
      </Button>

      <div className="mt-3.5 mb-3 flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-[13px] font-medium text-muted-foreground">Running now · {data.running}</h2>
        <ToggleGroup type="single" value={tier} onValueChange={(v) => v && setTier(v as Filter)} size="sm">
          <ToggleGroupItem value="all">All</ToggleGroupItem>
          <ToggleGroupItem value="tuk-tuk">Tuk-tuk</ToggleGroupItem>
          <ToggleGroupItem value="car">Car</ToggleGroupItem>
          <ToggleGroupItem value="bike">Bike</ToggleGroupItem>
        </ToggleGroup>
      </div>

      {/* phones: one operator at a time */}
      <div className="mb-3 flex gap-1 overflow-x-auto sm:hidden">
        {data.operators.map((o) => (
          <Button
            key={o.name}
            variant={tab === o.name ? "secondary" : "ghost"}
            size="sm"
            className="shrink-0"
            onClick={() => setTab(o.name)}
          >
            {o.name}
          </Button>
        ))}
      </div>

      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 sm:items-start">
        {data.operators.map((o) => {
          const rows = o.promos.filter((p) => match(p.tiers))
          return (
            <div key={o.name} className={tab === o.name ? "" : "hidden sm:block"}>
              <h3 className="mb-2.5 hidden flex-wrap items-center gap-2 text-[13px] font-medium text-foreground/80 sm:flex">
                <OperatorMark logo={o.logo} color={o.color} />
                {o.name}
                <span className="text-muted-foreground">{o.promos.length}</span>
                {o.note && <span className="w-full text-xs font-normal text-muted-foreground">{o.note}</span>}
              </h3>
              {rows.length ? (
                <div className="overflow-hidden rounded-lg border bg-card">
                  <ListHeader showDate={showDate} />
                  {rows.map((p) => (
                    <PromoRow key={p.name + p.offer + p.sortDate} p={p} showDate={showDate} />
                  ))}
                </div>
              ) : (
                <p className="py-1 text-[13px] text-muted-foreground">Nothing running</p>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
}
