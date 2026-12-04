import { useState } from "react"
import type { Promo } from "@/types"

const TUKTUK = "#E0910F"

export function PromoRow({ p, showDate }: { p: Promo; showDate: boolean }) {
  const [open, setOpen] = useState(false)
  const name = p.name ? (
    p.isCode ? (
      p.link ? (
        <a href={p.link} target="_blank" rel="noopener" className="font-mono text-foreground/75 hover:text-foreground">
          {p.name}
        </a>
      ) : (
        <span className="font-mono text-foreground/75">{p.name}</span>
      )
    ) : (
      <span className="text-foreground/75">{p.name}</span>
    )
  ) : null

  const parts: React.ReactNode[] = []
  if (name) parts.push(name)
  p.tiers.forEach((t) =>
    parts.push(
      <span key={t} style={t === "tuk-tuk" ? { color: TUKTUK } : undefined}>
        {t}
      </span>,
    ),
  )
  if (p.ends && !showDate) parts.push(<span key="end">Ends {p.ends}</span>)

  return (
    <div className={`grid border-t py-2.5 first:border-t-0 ${showDate ? "grid-cols-[40px_1fr_42px] gap-x-2 px-2.5" : "grid-cols-1 gap-x-2.5 px-3.5"}`}>
      {showDate && (
        <div className="border-r pt-0.5 text-xs leading-tight text-muted-foreground">
          {p.since && <div className="text-[10px]">since</div>}
          {p.date}
          {p.isNew && <div className="mt-1 text-[10px] font-medium text-green-300">New</div>}
        </div>
      )}
      <div className="min-w-0">
        <div className="flex items-baseline justify-between gap-2 text-sm font-semibold">
          <span className={showDate ? "text-[13px]" : ""}>{p.offer}</span>
          {p.isNew && !showDate && <span className="text-xs font-medium text-green-300">New</span>}
        </div>
        <div className="mt-0.5 text-xs text-muted-foreground">
          {parts.map((x, i) => (
            <span key={i}>
              {i > 0 && " · "}
              {x}
            </span>
          ))}
          {p.more.length > 0 && (
            <button
              onClick={() => setOpen(!open)}
              className="ml-1.5 tracking-widest text-muted-foreground hover:text-foreground"
              aria-label={open ? "Hide details" : "Show details"}
            >
              ···
            </button>
          )}
        </div>
        {open && (
          <div className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
            {p.more.map((m) => (
              <div key={m}>{m}</div>
            ))}
          </div>
        )}
      </div>
      {showDate && (
        <div className="border-l pt-0.5 pl-2 text-xs leading-tight text-muted-foreground">
          <div className="text-[10px]">until</div>
          {p.ends ?? "open"}
        </div>
      )}
    </div>
  )
}
