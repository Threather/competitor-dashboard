import { Fragment, useEffect, useRef, useState } from "react"
import L from "leaflet"
import { ChevronDown, ChevronLeft, ChevronRight } from "lucide-react"
import "leaflet/dist/leaflet.css"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, StickerData, StickerMonth, StickerSplit } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Sticker survey: whose sticker each three-wheeler carries. All totals come from sticker_data.py.
const GREY: Record<string, string> = { "No sticker": "#85858e", Other: "#3f3f46" }
const pct = (v: number) => v.toFixed(1) + "%"
const n = (v: number) => v.toLocaleString("en-US")
type Mark = (op: string) => { color: string; logo: string | null }

export function StickerSurvey({ data, s }: { data: DashboardData; s: StickerData }) {
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const mark: Mark = (o) => ({ color: ops[o]?.color ?? GREY[o], logo: ops[o]?.logo ?? null })
  const counted = s.months.filter((m) => m.share)
  const [key, setKey] = useState(counted[counted.length - 1].key)
  const i = counted.findIndex((m) => m.key === key)
  const m = counted[i], prev = counted[i - 1], next = counted[i + 1]
  const step = "flex h-full w-8 cursor-pointer items-center justify-center hover:bg-muted disabled:pointer-events-none disabled:opacity-30"
  const share = m.share!, counts = m.counts!
  // shown twice: above the cards and beside the place table
  const picker = (
        <div className="flex h-8 items-center divide-x overflow-hidden rounded-md border text-foreground">
          <button aria-label="Previous month" disabled={!prev} onClick={() => setKey(prev.key)} className={step}><ChevronLeft className="size-3.5" /></button>
          <div className="relative h-full">
            <select aria-label="Month" value={key} onChange={(e) => setKey(e.target.value)}
              className="h-full w-40 cursor-pointer appearance-none bg-background pr-8 pl-3 text-xs [color-scheme:dark] hover:bg-muted focus:outline-none focus-visible:bg-muted">
              {[...counted].reverse().map((x) => <option key={x.key} value={x.key}>{x.name} {x.year}</option>)}
            </select>
            <ChevronDown className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          </div>
          <button aria-label="Next month" disabled={!next} onClick={() => setKey(next.key)} className={step}><ChevronRight className="size-3.5" /></button>
        </div>
  )
  return (
    <section className="mt-6">
      {/* stays at the top while scrolling, so the month can be changed from the map and table */}
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <span>Month</span>
        {picker}
        <span className="ml-1">Phnom Penh · {n(m.n)} vehicles</span>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {s.ops.map((o) => {
          // difference of the two printed figures, so it can be redone by hand
          const diff = prev ? +(share[o] - prev.share![o]).toFixed(1) : null
          return (
            <div key={o} className="rounded-lg border px-4 py-3">
              <div className="flex items-center gap-2 text-[13px]"><OperatorMark {...mark(o)} />{o}</div>
              <div className="mt-1.5 flex flex-wrap items-baseline gap-x-2" title={`${n(counts[o])} of ${n(m.n)} vehicles`}>
                <span className="text-2xl font-semibold tabular-nums">{pct(share[o])}</span>
                <span className="text-xs text-muted-foreground">{m.label}{m.partial ? " so far" : ""}</span>
              </div>
              <div className="mt-1 text-xs text-muted-foreground tabular-nums">
                {diff == null ? "First month, nothing to compare" : <>
                  {pct(prev.share![o])} {prev.label} · <Change d={diff} unit=" points" />
                </>}
              </div>
            </div>
          )
        })}
      </div>
      <div className="mt-12">
        <h3 className="mb-3 text-sm font-medium">Share by month <span className="font-normal text-muted-foreground">· Phnom Penh only, the points visited every round</span></h3>
        <Trend months={s.months} ops={s.ops} mark={mark} picked={key} name="Phnom Penh" />
      </div>
      <div className="mt-12 grid items-start gap-x-8 gap-y-10 min-[1360px]:grid-cols-2">
        <PlaceMap m={m} ops={s.ops} mark={mark} />
        <PlaceTable m={m} prev={prev} ops={s.ops} mark={mark} picker={picker} months={s.months} />
      </div>
      <p className="mt-10 max-w-3xl text-xs leading-relaxed text-muted-foreground">
        Share = vehicles with that sticker ÷ every vehicle counted, no-sticker included. The small remainder is WOWNOW, other
        brands and vehicles with more than one sticker. Duplicates are not removed: this can move a monthly share by up to about 3 points in
        Phnom Penh and 7 in the provinces. A second counting point at Independence Monument was added in May 2026.
      </p>
    </section>
  )
}

// up green, down red, always against the month before
function Change({ d, unit = "" }: { d: number; unit?: string }) {
  if (d === 0) return <span className="whitespace-nowrap">{unit ? "no change" : "0.0"}</span>
  return (
    <span className={`font-medium whitespace-nowrap ${d > 0 ? "text-green-400" : "text-red-400"}`}>
      <span aria-label={d > 0 ? "up" : "down"}>{d > 0 ? "▲" : "▼"}</span> {Math.abs(d).toFixed(1)}{unit}
    </span>
  )
}

function Lines({ x, ops, mark }: { x: { share: Record<string, number>; counts: Record<string, number> }; ops: string[]; mark: Mark }) {
  return ops.map((o) => (
    <div key={o} className="grid grid-cols-[1fr_auto_42px] items-center gap-3">
      <span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: mark(o).color }} />{o}</span>
      <span className="text-right text-muted-foreground tabular-nums">{n(x.counts[o])}</span>
      <span className="text-right tabular-nums">{pct(x.share[o])}</span>
    </div>
  ))
}

type Point = Pick<StickerMonth, "key" | "label" | "name" | "year" | "n" | "share" | "counts">

function Trend({ months: ms, ops, mark, picked, name, height: H = 320 }: { months: Point[]; ops: string[]; mark: Mark; picked: string; name: string; height?: number }) {
  const box = useRef<HTMLDivElement>(null)
  const [W, setW] = useState(800)
  const [at, setAt] = useState<number | null>(null)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])
  const left = 44, right = 128, top = 12, bottom = 44
  const yTop = Math.ceil(Math.max(...ms.flatMap((m) => (m.share ? ops.map((o) => m.share![o]) : [0]))) / 10) * 10
  const X = (i: number) => left + 12 + (i / (ms.length - 1)) * (W - left - right - 24)
  const Y = (v: number) => top + (1 - v / yTop) * (H - top - bottom)
  // a month with no data breaks the line instead of being bridged
  const runs: number[][] = [[]]
  ms.forEach((m, i) => { if (m.share) runs[runs.length - 1].push(i); else runs.push([]) })
  const end = ms.length - 1
  // names at the line ends, nudged apart so they never overlap
  const lastAt = ms.reduce((a, m, i) => (m.share ? i : a), 0)
  const ends = ops.map((o) => ({ o, y: Y(ms[lastAt].share![o]) })).sort((a, b) => a.y - b.y)
  for (let i = ends.length - 2, max = H - bottom; i >= -1; i--) {
    const e = ends[i + 1]
    e.y = Math.min(e.y, max); max = e.y - 14
  }
  const gapEnd = (i: number) => { while (ms[i + 1] && !ms[i + 1].share) i++; return i }   // one label per gap
  const every = W < 560 ? 3 : 1
  const hit = at == null ? null : ms[at]
  return (
      <div ref={box} className="relative" onMouseLeave={() => setAt(null)}>
        <svg width={W} height={H} className="block" role="img" aria-label={`Sticker share by month, ${name}`}
          onMouseMove={(e) => {
            const x = e.clientX - e.currentTarget.getBoundingClientRect().left
            setAt(ms.reduce((a, _, i) => (Math.abs(X(i) - x) < Math.abs(X(a) - x) ? i : a), 0))
          }}>
          {Array.from({ length: yTop / 10 + 1 }, (_, i) => i * 10).map((v) => (
            <g key={v}>
              <line x1={left} x2={W - right} y1={Y(v)} y2={Y(v)} stroke="#232327" />
              <text x={left - 8} y={Y(v) + 4} textAnchor="end" fontSize="11" fill="#85858e">{v}%</text>
            </g>
          ))}
          {ms.map((m, i) => m.key === picked && <rect key="picked" x={X(i) - 12} width={24} y={top} height={H - top - bottom} rx={4} fill="#fff" opacity={0.07} />)}
          {ms.map((m, i) => (
            <g key={i} fontSize="11" fill="#85858e" textAnchor="middle">
              {(end - i) % every === 0 && <text x={X(i)} y={H - 24} fill={m.key === picked ? "#fafafa" : undefined}>{m.label}</text>}
              {((i === 0 && W >= 560) || m.label === "Jan") && <text x={X(i)} y={H - 8}>{m.year}</text>}
              {!m.share && ms[i - 1]?.share !== null && W >= 560 && <text x={(X(i) + X(gapEnd(i))) / 2} y={Y(yTop * 0.62)}>no data</text>}
            </g>
          ))}
          {at != null && <line x1={X(at)} x2={X(at)} y1={top} y2={H - bottom} stroke="#52525b" />}
          {ops.map((o) => (
            <g key={o}>
              {runs.map((r, k) => <polyline key={k} fill="none" stroke={mark(o).color} strokeWidth={2} strokeLinejoin="round"
                points={r.map((i) => `${X(i)},${Y(ms[i].share![o])}`).join(" ")} />)}
              {ms.map((m, i) => m.share && <circle key={i} cx={X(i)} cy={Y(m.share[o])} r={at === i ? 5 : 4} fill={mark(o).color} stroke="#09090b" strokeWidth={2} />)}
            </g>
          ))}
          {ends.map(({ o, y }) => <text key={o} x={X(end) + 12} y={y + 4} fontSize="12" fill="#d4d4d8">{o} {pct(ms[lastAt].share![o])}</text>)}
        </svg>
        {hit && at != null && (
          <div className="pointer-events-none absolute top-2 w-52 rounded-md border bg-popover px-3 py-2 text-xs shadow"
            style={{ left: Math.max(0, X(at) + 222 > W - right ? X(at) - 220 : X(at) + 12) }}>
            <div className="mb-1 font-medium">{hit.name} {hit.year}</div>
            {hit.share ? <><Lines x={{ share: hit.share, counts: hit.counts! }} ops={ops} mark={mark} /><div className="mt-1 text-muted-foreground">{n(hit.n)} vehicles counted</div></>
              : <div className="text-muted-foreground">Nothing collected</div>}
          </div>
        )}
      </div>
  )
}

type PlaceProps = { m: StickerMonth; ops: string[]; mark: Mark }

function ring(x: StickerSplit, ops: string[], mark: Mark, label: string) {
  const r = 14, c = 2 * Math.PI * r
  let from = 0
  const arcs = ops.map((o) => {
    const len = (x.counts[o] / x.n) * c
    const a = len > 0 ? `<circle cx="20" cy="20" r="${r}" fill="none" stroke="${mark(o).color}" stroke-width="8" stroke-dasharray="${Math.max(len - 1, 0.5)} ${c}" stroke-dashoffset="${-from}" transform="rotate(-90 20 20)"/>` : ""
    from += len
    return a
  }).join("")
  return `<svg width="40" height="40" style="display:block"><circle cx="20" cy="20" r="19" fill="#09090b"/>${arcs}</svg><div class="ring-label">${label}</div>`
}

function PlaceMap({ m, ops: main, mark }: PlaceProps) {
  const ops = [...main, "Other"]
  const box = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const [view, setView] = useState("all")
  const go = (v: string) => {
    setView(v)
    const pts = m.places.filter((p) => v === "all" || p.city === "Phnom Penh").map((p) => p.ll)
    mapRef.current?.fitBounds(L.latLngBounds(pts), { padding: [48, 48], animate: false })
  }
  useEffect(() => {
    if (!box.current) return
    const map = L.map(box.current, { scrollWheelZoom: false })
    mapRef.current = map
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap", maxZoom: 19, className: "map-dark" }).addTo(map)
    map.attributionControl.setPrefix(false)
    map.on("click focus", () => map.scrollWheelZoom.enable())
    map.on("mouseout", () => map.scrollWheelZoom.disable())
    map.fitBounds(L.latLngBounds(m.places.map((p) => p.ll)), { padding: [48, 48], animate: false })
    return () => { map.remove(); mapRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  // rings, redrawn when the month or the zoom changes; the view stays where the user left it
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const layer = L.layerGroup().addTo(map)
    const add = (x: StickerSplit, ll: [number, number], label: string, title: string) =>
      L.marker(ll, { title, icon: L.divIcon({ className: "", iconSize: [40, 40], iconAnchor: [20, 20], html: ring(x, ops, mark, label) }) })
        .addTo(layer).bindPopup(`<b>${title}</b>${ops.map((o) =>
          `<div class="ring-row"><span><i style="background:${mark(o).color}"></i>${o}</span><span>${n(x.counts[o])}</span><b>${pct(x.share[o])}</b></div>`).join("")}<div style="color:#85858e">${n(x.n)} vehicles counted, ${m.period}</div>`)
    const draw = () => {
      layer.clearLayers()
      // the two Phnom Penh points are 9 km apart: one ring until zoomed in far enough to separate them
      const near = map.getZoom() >= 11
      for (const p of m.places) if (near || p.city !== "Phnom Penh") add(p, p.ll, near ? p.name : p.city, `${p.name}, ${p.city}`)
      if (!near) add({ n: m.n, counts: m.counts!, share: m.share! }, [11.555, 104.889], "Phnom Penh", "Phnom Penh, both places")
    }
    draw()
    map.on("zoomend", draw)
    return () => { map.off("zoomend", draw); layer.remove() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m])
  return (
    <div>
      <div className="mb-3 flex min-h-8 flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">Where we count <span className="font-normal text-muted-foreground">· {m.period}</span></h3>
        <ToggleGroup type="single" size="sm" value={view} onValueChange={(v) => v && go(v)}>
          <ToggleGroupItem value="all">All places</ToggleGroupItem>
          <ToggleGroupItem value="pp">Phnom Penh</ToggleGroupItem>
        </ToggleGroup>
      </div>
      <div ref={box} className="isolate h-[420px] overflow-hidden rounded-lg border" />
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {ops.map((o) => <span key={o} className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: mark(o).color }} />{o}</span>)}
        <span>Click a ring for the numbers.</span>
      </div>
    </div>
  )
}

function PlaceTable({ m, prev, ops, mark, picker, months }: PlaceProps & { prev?: StickerMonth; picker: React.ReactNode; months: StickerMonth[] }) {
  const [open, setOpen] = useState<string | null>(null)
  const td = "py-2.5 pl-2 sm:pl-3 text-right tabular-nums whitespace-nowrap"
  return (
    <div className="min-w-0">
      <div className="mb-3 flex min-h-8 flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">By place{prev && <span className="font-normal text-muted-foreground"> · change vs {prev.label} in points</span>}<span className="block text-xs font-normal text-muted-foreground">Click a place for its graph</span></h3>
        {picker}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs sm:text-sm">
          <thead>
            <tr className="border-b text-[11px] sm:text-xs text-muted-foreground">
              <th className="py-2 text-left font-normal">Place</th>
              {ops.map((o) => <th key={o} className={td + " font-normal"}><span className="inline-flex items-center gap-1.5"><span className="hidden sm:inline"><OperatorMark {...mark(o)} size={14} /></span>{o}</span></th>)}
              <th className={td + " font-normal"}>Counted</th>
            </tr>
          </thead>
          <tbody>
            {m.places.map((p) => {
              const was = prev?.places.find((x) => x.name === p.name)
              return (
              <Fragment key={p.name}>
              <tr className="cursor-pointer border-b hover:bg-muted/40" onClick={() => setOpen(open === p.name ? null : p.name)}>
                <td className="py-2.5 sm:whitespace-nowrap">
                  <button aria-expanded={open === p.name} className="flex cursor-pointer items-center gap-1 text-left">
                    {p.name}<ChevronDown className={`hidden size-3.5 shrink-0 text-muted-foreground transition-transform sm:block ${open === p.name ? "rotate-180" : ""}`} />
                  </button><div className="text-xs text-muted-foreground">{p.city}</div></td>
                {ops.map((o) => (
                  <td key={o} className={td} title={`${n(p.counts[o])} of ${n(p.n)} vehicles${was ? ` · ${prev!.label}: ${pct(was.share[o])}, ${n(was.counts[o])} of ${n(was.n)}` : ""}`}>
                    {pct(p.share[o])}
                    {prev && <div className="text-xs text-muted-foreground">{was ? <Change d={+(p.share[o] - was.share[o]).toFixed(1)} /> : `not in ${prev.label}`}</div>}
                  </td>
                ))}
                <td className={td + " text-muted-foreground"}>{n(p.n)}</td>
              </tr>
              {open === p.name && (
                <tr className="border-b">
                  <td colSpan={ops.length + 2} className="max-w-0 py-4">
                    <Trend ops={ops} mark={mark} picked={m.key} name={p.name} height={240}
                      months={months.map((x) => {
                        const at = x.places.find((y) => y.name === p.name)
                        return { key: x.key, label: x.label, name: x.name, year: x.year, n: at?.n ?? 0, share: at?.share ?? null, counts: at?.counts ?? null }
                      })} />
                    {p.city !== "Phnom Penh" && <p className="mt-1 text-xs text-muted-foreground">Few vehicles are counted here each month, so small ups and downs are rough.</p>}
                  </td>
                </tr>
              )}
              </Fragment>
              )
            })}
          </tbody>
        </table>
      </div>
      {m.missing.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Not counted this month: {m.missing.join(", ")}</p>}
    </div>
  )
}
