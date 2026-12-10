import { useState } from "react"
import { Button } from "@/components/ui/button"
import type { Operator, Promo, Tier } from "@/types"
import { OperatorMark } from "./OperatorMark"
import { ListHeader, PromoRow } from "./PromoRow"

export type TierFilter = "all" | Exclude<Tier, "all">

// One list per operator, side by side (three per row), or one at a time on phones.
// Used for both "Running now" and "Old promotions".
export function OperatorLists({
  operators,
  pick,
  tier,
  showDetails,
  empty,
  kinds,
  kind,
}: {
  operators: Operator[]
  pick: (p: Promo) => boolean
  tier: TierFilter
  showDetails: boolean
  empty: string
  kinds: { key: string; label: string }[]
  kind: string
}) {
  const [tab, setTab] = useState(operators[0]?.name)
  const match = (tiers: Tier[]) => tier === "all" || tiers.includes(tier) || tiers.includes("all")

  return (
    <>
      <div className="mb-3 flex gap-1 overflow-x-auto sm:hidden">
        {operators.map((o) => (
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

      {/* Wide screens: each type is one band across three operators, so the rows line up. */}
      <div className="hidden lg:block">
        {Array.from({ length: Math.ceil(operators.length / 3) }, (_, i) => operators.slice(i * 3, i * 3 + 3)).map((trio, ti) => {
          // bands only for the main three; the small operators (a few offers each) get compact lists
          if (ti > 0) return (
            <div key={trio[0].name} className="mb-10 grid grid-cols-3 items-start gap-5">
              {trio.map((o) => {
                const all = o.promos.filter(pick)
                const rows = all.filter((p) => match(p.tiers) && (kind === "all" || p.kind === kind))
                return (
                  <div key={o.name}>
                    <h3 className="mb-2.5 flex flex-wrap items-center gap-2 text-[13px] font-medium text-foreground/80">
                      <OperatorMark logo={o.logo} color={o.color} />{o.name}
                      <span className="text-muted-foreground">{all.length}</span>
                      {o.note && <span className="w-full text-xs font-normal text-muted-foreground">{o.note}</span>}
                    </h3>
                    {rows.length ? (
                      <div className="overflow-hidden rounded-lg border bg-card">
                        <ListHeader showDate={showDetails} />
                        {rows.map((p) => (
                          <div key={p.name + p.offer + p.sortDate}>
                            {kind === "all" && <div className="border-t bg-zinc-800/70 px-2.5 py-1 text-[11px] font-semibold text-zinc-200 first:border-t-0">{kinds.find((k) => k.key === p.kind)?.label}</div>}
                            <PromoRow p={p} showDate={showDetails} />
                          </div>
                        ))}
                      </div>
                    ) : <p className="py-1 text-[13px] text-muted-foreground">{empty}</p>}
                  </div>
                )
              })}
            </div>
          )
          const lists = trio.map((o) => {
            const all = o.promos.filter(pick)
            return { o, all, rows: all.filter((p) => match(p.tiers) && (kind === "all" || p.kind === kind)) }
          })
          const bands = kinds.filter((k) => lists.some((l) => l.rows.some((p) => p.kind === k.key)))
          return (
            <div key={trio[0].name} className="mb-10">
              <div className="grid grid-cols-3 gap-5">
                {lists.map(({ o, all }) => (
                  <h3 key={o.name} className="mb-2.5 flex flex-wrap items-center gap-2 text-[13px] font-medium text-foreground/80">
                    <OperatorMark logo={o.logo} color={o.color} />
                    {o.name}
                    <span className="text-muted-foreground">{all.length}</span>
                    {o.note && <span className="w-full text-xs font-normal text-muted-foreground">{o.note}</span>}
                  </h3>
                ))}
              </div>
              {bands.length === 0 && (
                <div className="grid grid-cols-3 gap-5">
                  {lists.map(({ o }) => <p key={o.name} className="py-1 text-[13px] text-muted-foreground">{empty}</p>)}
                </div>
              )}
              {showDetails && bands.length > 0 && (
                <div className="grid grid-cols-3 gap-5">
                  {lists.map(({ o }) => <div key={o.name} className="rounded-t-lg border border-b-0 bg-card"><ListHeader showDate /></div>)}
                </div>
              )}
              {bands.map((b) => (
                <div key={b.key}>
                  {kind === "all" && (
                    <div className="mt-3 rounded-md bg-zinc-800 px-2.5 py-1.5 text-[12px] font-semibold text-zinc-100">{b.label}</div>
                  )}
                  <div className="mt-1.5 grid grid-cols-3 items-start gap-5">
                    {lists.map(({ o, rows }) => {
                      const these = rows.filter((p) => p.kind === b.key)
                      return these.length ? (
                        <div key={o.name} className="overflow-hidden rounded-lg border bg-card">
                          {these.map((p) => <PromoRow key={p.name + p.offer + p.sortDate} p={p} showDate={showDetails} />)}
                        </div>
                      ) : (
                        <div key={o.name} className="rounded-lg border border-dashed px-2.5 py-1 text-[11px] text-muted-foreground/50">–</div>
                      )
                    })}
                  </div>
                </div>
              ))}
            </div>
          )
        })}
      </div>

      {/* Phones and tablets: one list per operator, as before. */}
      <div className="grid gap-5 sm:grid-cols-2 sm:items-start lg:hidden">
        {operators.map((o) => {
          const all = o.promos.filter(pick)
          const rows = all.filter((p) => match(p.tiers) && (kind === "all" || p.kind === kind))
          // grouped by how the rider gets the discount, in the same order in every column
          const groups = kinds.map((k) => ({ ...k, rows: rows.filter((p) => p.kind === k.key) })).filter((g) => g.rows.length)
          return (
            <div key={o.name} className={tab === o.name ? "" : "hidden sm:block"}>
              <h3 className="mb-2.5 hidden flex-wrap items-center gap-2 text-[13px] font-medium text-foreground/80 sm:flex">
                <OperatorMark logo={o.logo} color={o.color} />
                {o.name}
                <span className="text-muted-foreground">{all.length}</span>
                {o.note && <span className="w-full text-xs font-normal text-muted-foreground">{o.note}</span>}
              </h3>
              {rows.length ? (
                <div className="overflow-hidden rounded-lg border bg-card">
                  <ListHeader showDate={showDetails} />
                  {groups.map((g) => (
                    <div key={g.key}>
                      {kind === "all" && (
                        <div className="border-t bg-zinc-800 px-2.5 py-1.5 text-[12px] font-semibold text-zinc-100 first:border-t-0">
                          {g.label} <span className="font-normal text-zinc-400">· {g.rows.length}</span>
                        </div>
                      )}
                      {g.rows.map((p) => (
                        <PromoRow key={p.name + p.offer + p.sortDate} p={p} showDate={showDetails} />
                      ))}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="py-1 text-[13px] text-muted-foreground">{empty}</p>
              )}
            </div>
          )
        })}
      </div>
    </>
  )
}
