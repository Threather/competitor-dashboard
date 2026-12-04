import { Button } from "@/components/ui/button"
import type { DateRange } from "@/types"

// From/To date filter with quick presets. null range = no filter.
// A promotion matches when it was running at any point inside the range.
export function DateFilter({
  range,
  onChange,
  today,
  historyFrom,
}: {
  range: DateRange | null
  onChange: (r: DateRange | null) => void
  today: string
  historyFrom: string
}) {
  const t = new Date(today + "T00:00:00")
  const iso = (d: Date) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
  const thisMonth = { from: iso(new Date(t.getFullYear(), t.getMonth(), 1)), to: today }
  const lastMonth = {
    from: iso(new Date(t.getFullYear(), t.getMonth() - 1, 1)),
    to: iso(new Date(t.getFullYear(), t.getMonth(), 0)),
  }
  const sinceStart = { from: historyFrom, to: today }
  const presets = [
    { label: "This month", r: thisMonth },
    { label: "Last month", r: lastMonth },
    { label: `Since ${new Date(historyFrom + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`, r: sinceStart },
  ]
  const same = (a: DateRange | null, b: DateRange) => a?.from === b.from && a?.to === b.to
  const input =
    "h-8 rounded-md border bg-transparent px-2 text-xs text-foreground [color-scheme:dark] focus:outline-none focus:ring-1 focus:ring-ring"

  const set = (from: string, to: string) => {
    if (!from && !to) return onChange(null)
    const f = from || historyFrom
    const tt = to || today
    onChange(f <= tt ? { from: f, to: tt } : { from: tt, to: f })
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <span>Dates</span>
      <input
        type="date"
        aria-label="From"
        className={input}
        min={historyFrom}
        max={today}
        value={range?.from ?? ""}
        onChange={(e) => set(e.target.value, range?.to ?? "")}
      />
      <span>to</span>
      <input
        type="date"
        aria-label="To"
        className={input}
        min={historyFrom}
        max={today}
        value={range?.to ?? ""}
        onChange={(e) => set(range?.from ?? "", e.target.value)}
      />
      {presets.map((p) => (
        <Button
          key={p.label}
          size="sm"
          variant={same(range, p.r) ? "secondary" : "ghost"}
          className="h-8 text-xs"
          onClick={() => onChange(p.r)}
        >
          {p.label}
        </Button>
      ))}
      {range && (
        <Button size="sm" variant="ghost" className="h-8 text-xs" onClick={() => onChange(null)}>
          Clear
        </Button>
      )}
    </div>
  )
}

export const overlaps = (p: { startISO: string; endISO: string }, r: DateRange | null) =>
  !r || (p.startISO <= r.to && p.endISO >= r.from)
