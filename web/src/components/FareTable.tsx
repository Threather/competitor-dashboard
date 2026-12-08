import { useMemo, useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, FareRow } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Fare: every quote in today's sheet, as collected. Numbers only -- analysis comes later.
const n = (x: number) => x.toLocaleString("en-US")

export function FareTable({ data }: { data: DashboardData }) {
  const f = data.fare
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const [loc, setLoc] = useState(f.locations[0]?.code ?? "PP")
  const [tier, setTier] = useState("all")

  const here = f.rows.filter((r) => r.loc === loc)
  const tiers = f.tiers.filter((t) => here.some((r) => r.tier === t))
  const cols = f.operators.filter((o) => here.some((r) => r.fare[o] != null))
  const groups = useMemo(() => {
    const g: { tier: string; rows: FareRow[] }[] = []
    for (const r of here.filter((r) => tier === "all" || r.tier === tier)) {
      const last = g[g.length - 1]
      if (last && last.tier === r.tier) last.rows.push(r)
      else g.push({ tier: r.tier, rows: [r] })
    }
    return g
  }, [here, tier])

  return (
    <section className="mt-11">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ToggleGroup type="single" size="sm" value={loc} onValueChange={(v) => { if (v) { setLoc(v); setTier("all") } }} className="flex-wrap">
          {f.locations.map((l) => <ToggleGroupItem key={l.code} value={l.code}>{l.name}</ToggleGroupItem>)}
        </ToggleGroup>
        <ToggleGroup type="single" size="sm" value={tier} onValueChange={(v) => v && setTier(v)} className="flex-wrap">
          <ToggleGroupItem value="all">All</ToggleGroupItem>
          {tiers.map((t) => <ToggleGroupItem key={t} value={t}>{t}</ToggleGroupItem>)}
        </ToggleGroup>
      </div>

      <h2 className="mt-8 mb-3 text-[13px] font-medium text-muted-foreground">
        Quoted fares, {f.date} · riel, before discount, no fees · as collected
      </h2>

      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[640px] text-sm">
          <thead>
            <tr className="border-b text-left text-xs text-muted-foreground">
              <th className="px-3 py-2.5 font-normal">Route</th>
              <th className="px-3 py-2.5 text-right font-normal">km</th>
              {cols.map((o) => (
                <th key={o} className="px-3 py-2.5 text-right font-normal">
                  <span className="inline-flex items-center gap-1.5">
                    <OperatorMark logo={ops[o]?.logo ?? null} color={ops[o]?.color ?? "#85858e"} size={14} />{o}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          {groups.map((g, gi) => (
            <tbody key={g.tier + gi}>
              <tr className="border-b bg-muted/30">
                <td className="px-3 py-2 text-[13px] font-medium" colSpan={2}>{g.tier}</td>
                {cols.map((o) => (
                  <td key={o} className="px-3 py-2 text-right text-xs text-muted-foreground">
                    {[...new Set(g.rows.map((r) => r.service[o]).filter(Boolean))].join(" / ") || "–"}
                  </td>
                ))}
              </tr>
              {g.rows.map((r, i) => (
                <tr key={r.route + r.tierKey + i} className="border-b last:border-0">
                  <td className="px-3 py-2">
                    <div className="leading-snug">{r.from} → {r.to}</div>
                    <div className="text-xs text-muted-foreground">{r.route}</div>
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">{r.km}</td>
                  {cols.map((o) => (
                    <td key={o} className="px-3 py-2 text-right whitespace-nowrap tabular-nums">
                      {r.fare[o] != null ? n(r.fare[o]!) : <span className="text-muted-foreground">–</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">
        From Fare Study Working V3, sheet Result. Each operator's tier name is under its column; – = not collected.
      </p>
    </section>
  )
}
