import { useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData } from "@/types"
import { OperatorMark } from "./OperatorMark"
import { PromoMap } from "./PromoMap"
import { RunningNow } from "./RunningNow"

// 2W (bike) tab, Kevin 14 Dec: who has a bike service, where it runs, its promotions, the map of
// bike-only offers, and the bike fare. Every value comes from build_dashboard.py (map_data.bike()).
const n = (x: number) => x.toLocaleString("en-US")
const CELL = {
  yes: { text: "Yes", cls: "text-green-400" },
  no: { text: "No", cls: "text-muted-foreground" },
  some: { text: "Some areas", cls: "text-green-400" },
  nc: { text: "Not collected", cls: "text-amber-300/90" },
}

export function TwoWheel({ data }: { data: DashboardData }) {
  const b = data.bike
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const withBike = b.zones.rows.filter((r) => r.cells.includes("yes")).map((r) => r.op)
  // promotion lists: only operators that run a bike service
  const promoData = {
    ...data,
    operators: data.operators.filter((o) => withBike.includes(o.name))
      .map((o) => ({ ...o, promos: o.promos.filter((p) => p.tiers.includes("bike")) /* only offers that name bike (Kevin) */ })),
  }
  const [loc, setLoc] = useState(b.blocks[0]?.code ?? "")
  const block = b.blocks.find((x) => x.code === loc) ?? b.blocks[0]

  return (
    <>
      {/* 1. who has it, and where */}
      <section className="mt-11">
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th className="px-3 py-2 font-normal">Operator</th>
                {b.zones.cols.map((c) => <th key={c} className="px-3 py-2 font-normal">{c}</th>)}
                <th className="px-3 py-2 font-normal">Note</th>
              </tr>
            </thead>
            <tbody>
              {b.zones.rows.map((r) => (
                <tr key={r.op} className="border-b last:border-0">
                  <td className="px-3 py-2.5 font-medium whitespace-nowrap">
                    <span className="flex items-center gap-2">
                      <OperatorMark logo={ops[r.op]?.logo ?? null} color={ops[r.op]?.color ?? "#85858e"} />{r.op}
                    </span>
                  </td>
                  {r.cells.map((c, i) => <td key={i} className={`px-3 py-2.5 whitespace-nowrap ${CELL[c].cls}`}>{CELL[c].text}</td>)}
                  <td className="px-3 py-2.5 text-xs text-muted-foreground">
                    {r.note}
                    {r.link && <> · <a href={r.link} target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-foreground">post</a></>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 2. promotions, bike only */}
      <RunningNow data={promoData} only="bike" />


      {/* 4. price */}
      <section className="mt-14">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-[13px] font-medium text-muted-foreground">Bike fare, {b.date} quotes, before discount</h2>
          {b.blocks.length > 1 && (
            <ToggleGroup type="single" size="sm" value={block?.code} onValueChange={(v) => v && setLoc(v)}>
              {b.blocks.map((x) => <ToggleGroupItem key={x.code} value={x.code}>{x.name}</ToggleGroupItem>)}
            </ToggleGroup>
          )}
        </div>
        {block && (<>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {block.rows.map((r) => (
              <div key={r.key} className="rounded-lg border px-4 py-3.5">
                <div className="flex items-center gap-2 text-[13px] text-muted-foreground">
                  <OperatorMark logo={ops[r.op]?.logo ?? null} color={ops[r.op]?.color ?? "#85858e"} />{r.op} · {r.service}
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2">
                  {[["Minimum", r.min], ["Base", block.baseOk ? r.base : null], ["Per km", r.perKm]].map(([l, v]) => (
                    <div key={l as string}>
                      <div className="text-xs text-muted-foreground">{l}</div>
                      <div className="text-lg font-semibold tabular-nums">{v == null ? "–" : n(v as number)}</div>
                    </div>
                  ))}
                </div>
                <div className="mt-1.5 text-xs text-muted-foreground">
                  {r.fee ? `Excludes ${n(r.fee)} riel platform fee` : "No platform fee"} · fit on {r.n} quotes at {r.time}, R² {r.r2}
                </div>
              </div>
            ))}
          </div>

          <p className="mt-4 mb-2 text-xs text-muted-foreground">
            The quotes behind it. Fare = larger of (minimum, base + per km × km) + platform fee. Base and per km are a straight line
            (OLS) through the routes of 1 km and longer, at {block.fitTime} where that slot was collected; quotes from other times are
            listed but not fitted. Minimum is the under-1 km quote minus the fee.
            {!block.baseOk && " No route under 1 km here, so per km only."}
          </p>
          <div className="overflow-x-auto rounded-lg border">
            <table className="w-full text-sm tabular-nums">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="px-3 py-2 font-normal">Time</th>
                  <th className="px-3 py-2 text-right font-normal">km</th>
                  {block.cols.map((c) => <th key={c.key} className="px-3 py-2 text-right font-normal">{c.op} {c.key.replace(/^Grab/, "")}</th>)}
                </tr>
              </thead>
              <tbody>
                {block.quotes.map((q) => (
                  <tr key={q.time + q.km} className="border-b last:border-0">
                    <td className="px-3 py-2 text-muted-foreground">{q.time}</td>
                    <td className="px-3 py-2 text-right">{q.km}</td>
                    {block.cols.map((c) => <td key={c.key} className="px-3 py-2 text-right">{q[c.key] != null ? n(q[c.key] as number) : "–"}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>)}
      </section>

      {/* map, last (Kevin), bike offers only */}
      <PromoMap data={{ ...data, map: b.map }} mapOnly title="Where bike promotions apply" />
      <footer className="mt-14 text-xs text-muted-foreground">
        Promotions: Facebook posts and Meta ads, terms as printed. Zones: checked in each app by PassApp's team. Fares: one
        day of quotes, so treat base and per km as a first reading.
      </footer>
    </>
  )
}
