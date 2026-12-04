import type { DateRange, Operator } from "@/types"
import { overlaps } from "./DateFilter"
import { OperatorMark } from "./OperatorMark"
import type { TierFilter } from "./OperatorLists"

const PASSAPP = "#E0910F"

// Biggest saving one rider can get in a month from a single promotion, per operator.
// Follows the tier filter ("All" means tuk-tuk, our tier) and the date filter
// (no dates = running today). Only promotions that work anywhere count; the
// stripOk flag is decided in build_dashboard.py.
export function SavingStrip({
  operators,
  tier,
  range,
}: {
  operators: Operator[]
  tier: TierFilter
  range: DateRange | null
}) {
  const t = tier === "all" ? "tuk-tuk" : tier
  const cells = operators
    .map((o) => {
      const best = o.promos
        .filter((p) => p.stripOk && p.month != null)
        .filter((p) => (range ? overlaps(p, range) : !p.ended))
        .filter((p) => p.tiers.includes(t) || p.tiers.includes("all"))
        .sort((a, b) => (b.month ?? 0) - (a.month ?? 0))[0]
      return best ? { o, p: best } : null
    })
    .filter((x) => x !== null)

  return (
    <section>
      <h2 className="mb-3 text-[13px] font-medium text-muted-foreground">
        Biggest {t} saving in a month from a promotion
      </h2>
      {cells.length ? (
        <div className="inline-grid max-w-full grid-cols-2 overflow-hidden rounded-lg border sm:auto-cols-[260px] sm:grid-flow-col sm:grid-cols-none">
          {cells.map(({ o, p }, i) => (
            <div key={o.name} className={`px-[18px] py-4 ${i > 0 ? "border-l" : ""}`}>
              <div className="flex items-center gap-2 text-[13px] text-muted-foreground">
                <OperatorMark logo={o.logo} color={o.color} />
                {o.name}
              </div>
              <div
                className="mt-1.5 mb-0.5 text-[26px] leading-tight font-semibold tracking-tight"
                style={o.name === "PassApp" ? { color: PASSAPP } : undefined}
              >
                {(p.month ?? 0).toLocaleString("en-US")}
                <span className="ml-1 text-[13px] font-normal text-muted-foreground">riel</span>
              </div>
              <div className="text-xs text-muted-foreground">
                {p.name} · {p.monthHow}
                {p.ended && <span className="text-red-300/80"> · ended {p.endedOn}</span>}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-[13px] text-muted-foreground">No {t} promotion that works anywhere in this period.</p>
      )}
    </section>
  )
}
