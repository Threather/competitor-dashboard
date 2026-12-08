import { useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, FareBlock } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Fare: each operator's own vehicles with base fare and riel per km, operators side by side.
// Numbers only for now; analysis goes at the bottom later.
const n = (x: number) => x.toLocaleString("en-US")

export function FareTable({ data }: { data: DashboardData }) {
  const f = data.fare
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const [sec, setSec] = useState(f.sections.find((s) => s.key === "pp") ? "pp" : f.sections[0].key)
  const section = f.sections.find((s) => s.key === sec)!

  return (
    <section className="mt-11">
      <ToggleGroup type="single" size="sm" value={sec} onValueChange={(v) => v && setSec(v)}>
        {f.sections.map((s) => <ToggleGroupItem key={s.key} value={s.key}>{s.name}</ToggleGroupItem>)}
      </ToggleGroup>
      <p className="mt-4 text-[13px] text-muted-foreground">
        Base fare and riel per km, from the quotes collected {f.date}. Before discount, no fees.
      </p>
      <div className="mt-6 grid gap-10">
        {section.blocks.map((b) => (
          <Block key={b.code} b={b} cols={f.operators} ops={ops} showName={section.blocks.length > 1} />
        ))}
      </div>
    </section>
  )
}

function Block({ b, cols, ops, showName }: {
  b: FareBlock; cols: string[]; ops: Record<string, { logo: string | null; color: string }>; showName: boolean
}) {
  return (
    <div>
      <h3 className="mb-3 text-sm font-medium">
        {showName && <>{b.name} <span className="font-normal text-muted-foreground">· </span></>}
        <span className="font-normal text-muted-foreground">
          {b.routes} routes, {b.km[0]}–{b.km[1]} km{!b.baseOk && " · per km only: no short routes to measure a base fare"}
        </span>
      </h3>
      <div className="overflow-x-auto">
        <div className="grid min-w-[1000px] grid-cols-5 gap-3">
          {cols.map((o) => {
            const items = b.lists[o] ?? []
            return (
              <div key={o} className="rounded-lg border">
                <div className="flex items-center gap-2 border-b px-3 py-2.5 text-sm font-medium">
                  <OperatorMark logo={ops[o]?.logo ?? null} color={ops[o]?.color ?? "#85858e"} />{o}
                </div>
                {items.length ? (
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-xs text-muted-foreground">
                        <th className="px-3 pt-2 pb-1 text-left font-normal">Vehicle</th>
                        {b.baseOk && <th className="px-2 pt-2 pb-1 text-right font-normal">Base</th>}
                        <th className="px-3 pt-2 pb-1 text-right font-normal">/km</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((c) => (
                        <tr key={c.service} className="align-top">
                          <td className="px-3 py-1.5 leading-snug">{c.service}</td>
                          {b.baseOk && <td className="px-2 py-1.5 text-right tabular-nums">{n(c.base)}</td>}
                          <td className="px-3 py-1.5 text-right tabular-nums">{n(c.perKm)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="px-3 py-3 text-xs text-muted-foreground">Not collected here</p>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
