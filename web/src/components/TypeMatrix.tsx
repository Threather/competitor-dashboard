import type { Operator, Promo } from "@/types"
import { OperatorMark } from "./OperatorMark"

// How many promotions of each type each operator is running: the 5-second overview.
// Numbers only. Click a row (or a number) to show just that type in the lists below; click again to clear.
export function TypeMatrix({
  operators,
  kinds,
  pick,
  kind,
  onKind,
}: {
  operators: Operator[]
  kinds: { key: string; label: string }[]
  pick: (p: Promo) => boolean
  kind: string
  onKind: (k: string) => void
}) {
  const ops = operators.filter((o) => o.promos.some(pick))
  const n = (o: Operator, k: string) => o.promos.filter((p) => pick(p) && p.kind === k).length
  const rows = kinds.filter((k) => ops.some((o) => n(o, k.key)))
  const toggle = (k: string) => onKind(kind === k ? "all" : k)

  return (
    <section>
      <h2 className="mb-3 text-[13px] font-medium text-muted-foreground">
        Promotions by type{kind !== "all" && <button onClick={() => onKind("all")} className="ml-2 text-xs text-sky-300 hover:underline">show all types</button>}
      </h2>
      <div className="overflow-x-auto">
        <table className="text-[13px] tabular-nums">
          <thead>
            <tr className="text-xs text-muted-foreground">
              <th className="pr-6 pb-2 text-left font-normal" />
              {ops.map((o) => (
                <th key={o.name} className="px-4 pb-2 font-normal">
                  <span className="inline-flex items-center gap-1.5"><OperatorMark logo={o.logo} color={o.color} size={14} />{o.name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((k) => {
              const on = kind === k.key
              return (
                <tr key={k.key} onClick={() => toggle(k.key)}
                  className={`cursor-pointer border-t border-border/50 hover:bg-muted/40 ${on ? "bg-muted/60" : ""}`}>
                  <td className={`py-1.5 pr-6 whitespace-nowrap ${on ? "font-semibold" : ""}`}>{k.label}</td>
                  {ops.map((o) => {
                    const v = n(o, k.key)
                    return (
                      <td key={o.name} className={`px-4 py-1.5 text-center ${v ? "font-medium" : "text-muted-foreground/40"}`}>
                        {v || "–"}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
            <tr className="border-t text-muted-foreground">
              <td className="py-1.5 pr-6">Total</td>
              {ops.map((o) => <td key={o.name} className="px-4 py-1.5 text-center">{o.promos.filter(pick).length}</td>)}
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  )
}
