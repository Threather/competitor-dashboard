import { useState } from "react"
import type { Promo } from "@/types"

const TUKTUK = "#E0910F"
const SCOPE_LABEL = { anywhere: "Anywhere", destination: "Destination", province: "Province" } as const

// Column widths shared by the header row and every promotion row.
export const gridCols = (showDate: boolean) =>
  showDate ? "grid-cols-[34px_minmax(0,1fr)_64px_68px_38px]" : "grid-cols-1"

export function ListHeader({ showDate }: { showDate: boolean }) {
  if (!showDate) return null
  return (
    <div className={`grid gap-x-2 border-b px-2.5 py-1.5 text-[10px] text-muted-foreground ${gridCols(showDate)}`}>
      {showDate && <span>Posted</span>}
      <span>Offer</span>
      <span>For</span>
      <span>Where</span>
      {showDate && <span>Until</span>}
    </div>
  )
}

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
    ) : p.link ? (
      // code-less offers (partner coupons, ad-only codes) link to their post or ad too
      <a href={p.link} target="_blank" rel="noopener" className="text-foreground/75 hover:text-foreground">{p.name}</a>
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
  if (p.when) parts.push(<span key="when" className="text-sky-300">{p.when}</span>)
  if (p.ended && !showDate) parts.push(<span key="end" className="text-red-300/80">Ended {p.endedOn}</span>)
  else if (p.ends && !showDate) parts.push(<span key="end">Ends {p.ends}</span>)

  return (
    <div className={`grid gap-x-2 border-t px-2.5 py-2 first:border-t-0 ${gridCols(showDate)}`}>
      {showDate && (
        <div className="pt-0.5 text-[11px] leading-tight text-muted-foreground">
          {p.since && <div className="text-[9px]">since</div>}
          {p.date}
          {p.isNew && !p.ended && <div className="mt-1 text-[9px] font-medium text-green-300">New</div>}
        </div>
      )}
      <div className={`min-w-0 ${p.ended ? "opacity-60" : ""}`}>
        <div className="flex items-baseline justify-between gap-2 text-[13px] leading-snug font-semibold">
          <span>{p.offer}</span>
          {p.isNew && !p.ended && !showDate && <span className="text-[11px] font-medium text-green-300">New</span>}
          {p.isAd && <span className="rounded border px-1 text-[10px] text-muted-foreground" title="Seen only as a paid ad in the Meta Ad Library, not on the Facebook page">Ad only</span>}
        </div>
        <div className="mt-0.5 text-[11px] text-muted-foreground">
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
          <div className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">
            {p.more.map((m) => (
              <div key={m}>{m}</div>
            ))}
          </div>
        )}
      </div>
      {showDate && (
        <div className={`pt-0.5 text-[11px] leading-tight ${p.whoLimited ? "text-amber-300" : "text-muted-foreground"}`}>{p.who}</div>
      )}
      {showDate && (<div className="pt-0.5 text-[11px] leading-tight">
        <div className={p.scope === "anywhere" ? "text-muted-foreground" : "text-sky-300"}>{SCOPE_LABEL[p.scope]}</div>
        {p.place && <div className="mt-0.5 text-[10px] text-muted-foreground">{p.place}</div>}
      </div>)}
      {showDate && (
        <div className="pt-0.5 text-[11px] leading-tight text-muted-foreground">
          {p.ended ? (
            <span className="text-red-300/80">
              <span className="block text-[9px]">ended</span>
              {p.endedOn}
            </span>
          ) : (
            p.ends ?? "open"
          )}
        </div>
      )}
    </div>
  )
}
