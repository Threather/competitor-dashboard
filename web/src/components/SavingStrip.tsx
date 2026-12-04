import type { DashboardData } from "@/types"
import { OperatorMark } from "./OperatorMark"

const PASSAPP = "#E0910F"

export function SavingStrip({ data }: { data: DashboardData }) {
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  return (
    <section>
      <h2 className="mb-3 text-[13px] font-medium text-muted-foreground">
        Biggest tuk-tuk saving in a month from a promotion
      </h2>
      <div className="inline-grid max-w-full grid-cols-2 overflow-hidden rounded-lg border sm:auto-cols-[260px] sm:grid-flow-col sm:grid-cols-none">
        {data.strip.cells.map((c, i) => {
          const op = ops[c.op]
          return (
            <div key={c.op} className={`px-[18px] py-4 ${i > 0 ? "border-l" : ""}`}>
              <div className="flex items-center gap-2 text-[13px] text-muted-foreground">
                <OperatorMark logo={op?.logo ?? null} color={op?.color ?? "#888"} />
                {c.op}
              </div>
              <div
                className="mt-1.5 mb-0.5 text-[26px] leading-tight font-semibold tracking-tight"
                style={c.op === "PassApp" ? { color: PASSAPP } : undefined}
              >
                {c.value.toLocaleString("en-US")}
                <span className="ml-1 text-[13px] font-normal text-muted-foreground">riel</span>
              </div>
              <div className="text-xs text-muted-foreground">
                {c.code} · {c.how}
              </div>
            </div>
          )
        })}
      </div>
      {data.strip.note && <p className="mt-2.5 text-xs text-muted-foreground">{data.strip.note}</p>}
    </section>
  )
}
