import { useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData } from "@/types"
import { FareSummary } from "./FareSummary"
import { FareTable } from "./FareTable"

// Fare tab: the daily survey (every vehicle in one table), or the rate cards.
export function FareTab({ data }: { data: DashboardData }) {
  const [view, setView] = useState("daily")
  if (!data.fareDaily) return <FareTable data={data} />
  return (
    <>
      <ToggleGroup type="single" variant="outline" spacing={0} value={view} onValueChange={(v) => v && setView(v)} className="mt-8 -mb-3">
        <ToggleGroupItem value="daily" className="px-4!">Daily summary</ToggleGroupItem>
        <ToggleGroupItem value="rates" className="px-4!">Rates</ToggleGroupItem>
      </ToggleGroup>
      {view === "daily" ? <FareSummary data={data} f={data.fareDaily} /> : <FareTable data={data} />}
    </>
  )
}
