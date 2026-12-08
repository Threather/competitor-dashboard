import { useState } from "react"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, FareBlock, FareCell } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Fare: each operator's own vehicles with base fare and riel per km, operators side by side.
// One location at a time; operators with nothing collected there are left out.
// Numbers only for now; analysis goes at the bottom later.
const n = (x: number) => x.toLocaleString("en-US")

export function FareTable({ data }: { data: DashboardData }) {
  const f = data.fare
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const [sec, setSec] = useState(f.sections.find((s) => s.key === "pp") ? "pp" : f.sections[0].key)
  const section = f.sections.find((s) => s.key === sec)!
  const [prov, setProv] = useState(f.sections.find((s) => s.key === "province")?.blocks[0]?.code ?? "")
  const block = section.blocks.length > 1 ? section.blocks.find((b) => b.code === prov) ?? section.blocks[0] : section.blocks[0]

  return (
    <section className="mt-11">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <ToggleGroup type="single" size="sm" value={sec} onValueChange={(v) => v && setSec(v)}>
          {f.sections.map((s) => <ToggleGroupItem key={s.key} value={s.key}>{s.name}</ToggleGroupItem>)}
        </ToggleGroup>
        {section.blocks.length > 1 && (
          <ToggleGroup type="single" size="sm" value={block.code} onValueChange={(v) => v && setProv(v)} className="flex-wrap">
            {section.blocks.map((b) => <ToggleGroupItem key={b.code} value={b.code}>{b.name}</ToggleGroupItem>)}
          </ToggleGroup>
        )}
      </div>
      <p className="mt-4 text-[13px] text-muted-foreground">
        Base fare and riel per km, {f.date} · {block.routes} routes, {block.km[0]}–{block.km[1]} km · before discount, no fees
        {!block.baseOk && " · per km only, no short routes to measure a base fare"}
      </p>
      {block && <Block b={block} cols={f.operators} ops={ops} />}
    </section>
  )
}

function Block({ b, cols, ops }: {
  b: FareBlock; cols: string[]; ops: Record<string, { logo: string | null; color: string }>
}) {
  const shown = cols.filter((o) => b.lists[o]?.length)
  const empty = cols.filter((o) => !b.lists[o]?.length)
  return (
    <div className="mt-5">
      <div className="overflow-x-auto">
        <div className="inline-grid divide-x border-y" style={{ gridTemplateColumns: `repeat(${shown.length}, minmax(230px, 280px))` }}>
          {shown.map((o) => (
            <div key={o} className="px-4 pt-3 pb-4">
              <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                <OperatorMark logo={ops[o]?.logo ?? null} color={ops[o]?.color ?? "#85858e"} />{o}
              </div>
              <List items={b.lists[o]} baseOk={b.baseOk} />
            </div>
          ))}
        </div>
      </div>
      {empty.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Not collected here: {empty.join(", ")}</p>}
    </div>
  )
}

function List({ items, baseOk }: { items: FareCell[]; baseOk: boolean }) {
  const groups = (["3W", "4W"] as const).map((k) => ({ k, rows: items.filter((i) => i.kind === k) })).filter((g) => g.rows.length)
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-[11px] text-muted-foreground">
          <th className="pb-1 text-left font-normal" />
          {baseOk && <th className="pb-1 text-right font-normal">Base</th>}
          <th className="pb-1 pl-3 text-right font-normal">/km</th>
        </tr>
      </thead>
      {groups.map((g) => (
        <tbody key={g.k}>
          <tr><td colSpan={3} className="pt-2 pb-0.5 text-[11px] text-muted-foreground">{g.k === "3W" ? "Tuk-tuk" : "Car"}</td></tr>
          {g.rows.map((c) => (
            <tr key={c.full}>
              <td className="py-1 pr-2 whitespace-nowrap" title={c.full}>{c.service}</td>
              {baseOk && <td className="py-1 text-right tabular-nums">{n(c.base)}</td>}
              <td className="py-1 pl-3 text-right tabular-nums text-muted-foreground">{n(c.perKm)}</td>
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  )
}
