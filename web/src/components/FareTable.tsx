import { useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, FareBlock } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Fare: base + per km for every PassApp vehicle against each operator's matching tier.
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
        Base fare + riel per km, from the quotes collected {f.date}. Before discount, no fees.
      </p>
      <div className="mt-6 grid gap-8">
        {section.blocks.map((b) => <Block key={b.code} b={b} cols={f.operators} ops={ops} showName={section.blocks.length > 1} />)}
      </div>
    </section>
  )
}

function Block({ b, cols, ops, showName }: {
  b: FareBlock; cols: string[]; ops: Record<string, { logo: string | null; color: string }>; showName: boolean
}) {
  return (
    <div>
      <h3 className="mb-2 text-sm font-medium">
        {showName && <>{b.name} <span className="font-normal text-muted-foreground">· </span></>}
        <span className="font-normal text-muted-foreground">{b.routes} routes, {b.km[0]}–{b.km[1]} km{!b.baseOk && " · per km only: no short routes to measure a base fare"}</span>
      </h3>
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[760px] table-fixed text-sm">
          <thead>
            <tr className="border-b text-left text-xs text-muted-foreground">
              <th className="w-[120px] px-3 py-2.5 font-normal">Vehicle</th>
              {cols.map((o) => (
                <th key={o} className="px-3 py-2.5 font-normal">
                  <span className="inline-flex items-center gap-1.5">
                    <OperatorMark logo={ops[o]?.logo ?? null} color={ops[o]?.color ?? "#85858e"} size={14} />{o}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {b.rows.map((r) => (
              <tr key={r.passapp} className="border-b align-top last:border-0">
                <td className="px-3 py-3 font-medium">{r.tier}</td>
                {cols.map((o) => (
                  <td key={o} className="px-3 py-3">
                    {r.cells[o]?.length ? r.cells[o].map((c) => (
                      <div key={c.service} className="mb-1 last:mb-0">
                        <div className="tabular-nums whitespace-nowrap">
                          {b.baseOk && <>{n(c.base)} <span className="text-muted-foreground">+</span> </>}{n(c.perKm)}<span className="text-xs text-muted-foreground">/km</span>
                        </div>
                        <div className="text-xs text-muted-foreground">{c.service}</div>
                      </div>
                    )) : <span className="text-muted-foreground">–</span>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
