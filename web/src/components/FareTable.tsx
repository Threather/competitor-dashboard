import { useEffect, useMemo, useRef, useState } from "react"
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
        Minimum fare, base fare and riel per km, {f.date} · {block.routes} routes, {block.km[0]}–{block.km[1]} km · before discount · all exclude an assumed {f.fee} riel platform fee (TADA charges none)
        {!block.baseOk && " · per km only, no routes under 1 km to measure minimum or base"}
      </p>
      {block && <Block b={block} cols={f.operators} ops={ops} />}
      {block && <FareChart key={"c" + block.code} b={block} cols={f.operators} ops={ops} />}
      {block && <Method key={block.code} b={block} date={f.date} fee={f.fee} all={f.sections.flatMap((x) => x.blocks)} />}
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
        <div className="inline-grid divide-x border-y" style={{ gridTemplateColumns: `repeat(${shown.length}, minmax(310px, 340px))` }}>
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
          {baseOk && <th className="pb-1 text-right font-normal">Min</th>}
          {baseOk && <th className="pb-1 pl-3 text-right font-normal">Base</th>}
          <th className="pb-1 pl-3 text-right font-normal">/km</th>
        </tr>
      </thead>
      {groups.map((g) => (
        <tbody key={g.k}>
          <tr><td colSpan={4} className="pt-2 pb-0.5 text-[11px] text-muted-foreground">{g.k === "3W" ? "Tuk-tuk" : "Car"}</td></tr>
          {g.rows.map((c) => (
            <tr key={c.full}>
              <td className="py-1 pr-2 whitespace-nowrap" title={c.full}>{c.service}</td>
              {baseOk && <td className="py-1 text-right tabular-nums">{c.min != null ? n(c.min) : "–"}</td>}
              {baseOk && <td className="py-1 pl-3 text-right tabular-nums">{n(c.base)}</td>}
              <td className="py-1 pl-3 text-right tabular-nums text-muted-foreground">{n(c.perKm)}</td>
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  )
}

// Least squares on the cheapest quote at each distance -- the same sums build_dashboard.py does.
function fit(pts: { km: number; fare: number }[]) {
  const byKm = new Map<number, number>()
  for (const p of pts) byKm.set(p.km, Math.min(byKm.get(p.km) ?? Infinity, p.fare))
  const xs = [...byKm.keys()].sort((a, b) => a - b), ys = xs.map((x) => byKm.get(x)!)
  const k = xs.length, mx = xs.reduce((a, b) => a + b, 0) / k, my = ys.reduce((a, b) => a + b, 0) / k
  const sxy = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0), sxx = xs.reduce((a, x) => a + (x - mx) ** 2, 0)
  const perKm = sxy / sxx, base = my - perKm * mx
  // fit check: R² = 1 − (squared misses ÷ squared spread around the average)
  const res = xs.map((x, i) => ys[i] - (base + perKm * x))
  const ssRes = res.reduce((a, e) => a + e * e, 0), ssTot = ys.reduce((a, y) => a + (y - my) ** 2, 0)
  const avgMiss = res.reduce((a, e) => a + Math.abs(e), 0) / k
  return { xs, ys, mx, my, sxy, sxx, perKm, base, res, r2: 1 - ssRes / ssTot, avgMiss }
}

function csv(rows: (string | number)[][]) {
  const cell = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v))
  return rows.map((r) => r.map(cell).join(",")).join("\r\n")
}

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }))
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
}

function Method({ b, date, fee: feeAll, all }: { b: FareBlock; date: string; fee: number; all: FareBlock[] }) {
  // same order as the lists above: PassApp first, tuk-tuks before cars
  const pairs = useMemo(() => Object.entries(b.lists).flatMap(([o, items]) => items.map((i) => `${o}|${i.service}`)), [b])
  const [pick, setPick] = useState(pairs[0] ?? "")
  // default comparison: Grab's standard tuk-tuk when it was collected here
  const [vs, setVs] = useState(pairs.find((p) => p === "Grab|Tuk Tuk") ?? "")
  const [op, service] = pick.split("|")
  const mine = b.quotes.filter((q) => q.op === op && q.service === service)
  const r = fit(mine.filter((q) => q.km >= 1))
  const under = mine.filter((q) => q.km < 1).sort((x, y) => x.fare - y.fare)[0]
  const fee = (b.lists[op] ?? []).find((i) => i.service === service)?.fee ?? feeAll
  const d = (x: number, p = 0) => x.toLocaleString("en-US", { maximumFractionDigits: p, minimumFractionDigits: p })
  const head = ["Date", "Location", "Route", "km", "Operator", "Vehicle", "Quoted fare (riel)"]
  const rows = (bs: FareBlock[]) => bs.flatMap((x) => x.quotes.map((q) => [date, x.name, q.route, q.km, q.op, q.service, q.fare]))
  const file = (s: string) => `fares-${s}-${date.replace(/ /g, "-")}.csv`

  return (
    <div className="mt-12 text-sm">
      <div className="max-w-3xl">
      <h3 className="text-sm font-medium">How minimum fare, base fare and per km are worked out</h3>
      <p className="mt-2 text-muted-foreground leading-relaxed">
        Each app charges the larger of a <b className="font-medium text-foreground">minimum fare</b> and
        {" "}<b className="font-medium text-foreground">base fare + rate per km × distance</b>, plus a platform fee. We don't
        know each app's fee, so we assume {feeAll} riel for every operator except TADA, which charges riders none (it takes its commission when the driver cashes out). Trips under 1 km only ever pay the minimum,
        so the minimum is today's under-1 km quote less the fee. For base and per km we take the quotes on routes of
        1 km and more (the cheaper one where two routes are the same distance) and draw the straight line closest to
        them (least squares): its slope is the rate per km, and where it starts at 0 km, less the fee, is the base.
      </p>
      <p className="mt-3 text-muted-foreground">
        Pricing model: <b className="font-medium text-foreground">distance-based fare with a minimum fare</b> (piecewise linear).
        Method for base and per km: <b className="font-medium text-foreground">simple linear regression, ordinary least squares (OLS)</b>,
        the same as Excel's SLOPE and INTERCEPT.
      </p>
      <div className="mt-3 rounded-lg border px-4 py-3 font-mono text-[13px] leading-7">
        Fare = larger of (Minimum, Base + Per km × Distance) + Platform fee ({feeAll} assumed; TADA 0)<br />
        Minimum = quote under 1 km − {fee}<br />
        Per km = Σ (km − average km) × (fare − average fare) ÷ Σ (km − average km)²   (routes ≥ 1 km)<br />
        Base = average fare − Per km × average km − {fee}
      </div>
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground">Worked example</span>
        <select value={pick} onChange={(e) => setPick(e.target.value)} className="h-8 rounded-md border bg-transparent px-2">
          {pairs.map((p) => <option key={p} value={p}>{p.replace("|", " · ")}</option>)}
        </select>
        <span className="ml-2 text-muted-foreground">Compare with</span>
        <select value={vs} onChange={(e) => setVs(e.target.value)} className="h-8 rounded-md border bg-transparent px-2">
          <option value="">Nothing</option>
          {pairs.filter((p) => p !== pick).map((p) => <option key={p} value={p}>{p.replace("|", " · ")}</option>)}
        </select>
      </div>
      {/* comparison on the left, the worked sums on the right */}
      <div className="flex flex-wrap items-start gap-x-12 gap-y-6">
      {vs && vs !== pick && <Compare b={b} a={pick} c={vs} feeAll={feeAll} />}
      {r.xs.length >= 2 && (
        <div className="mt-4 overflow-x-auto">
          <table className="text-[13px] tabular-nums">
            <thead>
              <tr className="text-xs text-muted-foreground">
                {["km", "Quoted fare", "km − avg", "fare − avg", "multiply", "(km − avg)²", "Line gives (incl. fee)", "Difference"].map((h) => (
                  <th key={h} className="px-3 py-1 text-right font-normal first:pl-0">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.xs.map((x, i) => (
                <tr key={x}>
                  <td className="py-1 pr-3 text-right">{x}</td>
                  <td className="px-3 py-1 text-right">{d(r.ys[i])}</td>
                  <td className="px-3 py-1 text-right">{d(x - r.mx, 2)}</td>
                  <td className="px-3 py-1 text-right">{d(r.ys[i] - r.my, 1)}</td>
                  <td className="px-3 py-1 text-right">{d((x - r.mx) * (r.ys[i] - r.my), 1)}</td>
                  <td className="px-3 py-1 text-right">{d((x - r.mx) ** 2, 2)}</td>
                  <td className="px-3 py-1 text-right text-muted-foreground">{d(r.base + r.perKm * x)}</td>
                  <td className="px-3 py-1 text-right text-muted-foreground">{r.res[i] > 0 ? "+" : ""}{d(r.res[i])}</td>
                </tr>
              ))}
              <tr className="border-t text-muted-foreground">
                <td className="py-1 pr-3 text-right">avg {d(r.mx, 2)}</td>
                <td className="px-3 py-1 text-right">avg {d(r.my, 1)}</td>
                <td /><td />
                <td className="px-3 py-1 text-right">Σ {d(r.sxy, 1)}</td>
                <td className="px-3 py-1 text-right">Σ {d(r.sxx, 2)}</td>
                <td /><td className="px-3 py-1 text-right">avg ±{d(r.avgMiss)}</td>
              </tr>
            </tbody>
          </table>
          <p className="mt-3 leading-7">
            {under && <>Minimum = {d(under.fare)} (quote at {under.km} km) − {fee} = <b className="font-medium">{d(under.fare - fee)}</b> riel<br /></>}
            Per km = {d(r.sxy, 1)} ÷ {d(r.sxx, 2)} = <b className="font-medium">{d(r.perKm)}</b> riel<br />
            Base = {d(r.my, 1)} − {d(r.perKm, 2)} × {d(r.mx, 2)} − {fee} = <b className="font-medium">{d(r.base - fee)}</b> riel
            {!b.baseOk && <span className="text-muted-foreground"> (not shown above: these routes start at {b.km[0]} km)</span>}
          </p>
          <p className="mt-2 text-muted-foreground">
            Fit check: <b className="font-medium text-foreground">R² = {r.r2.toFixed(3)}</b> (1.000 = the line passes through every
            quote) · the line misses the real quotes by {d(r.avgMiss)} riel on average.
          </p>
        </div>
      )}
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        <button onClick={() => download(file(b.name.toLowerCase().replace(/ /g, "-")), csv([head, ...rows([b])]))}
          className="h-8 rounded-md border px-3 text-[13px] hover:bg-muted">Download {b.name} quotes (CSV)</button>
        <button onClick={() => download(file("all"), csv([head, ...rows(all)]))}
          className="h-8 rounded-md border px-3 text-[13px] hover:bg-muted">Download all locations (CSV)</button>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">Every quote collected {date}, one row each. In Excel, on the routes of 1 km and more, =SLOPE(fares, km) gives the per km and =INTERCEPT(fares, km) − {fee} the base.</p>
    </div>
  )
}

// Price by distance, one line per operator. Real quotes as dots, joined in km order.
// Each operator's main tier: tuk-tuk, or its standard 4-seat car.
const MAIN = {
  "3W": { PassApp: "Rickshaw", Grab: "Tuk Tuk", TADA: "Tuk Tuk", WOWNOW: "Tuktuk", Limi: "Tuktuk" },
  "4W": { PassApp: "Standard", Grab: "Standard 4-seat", TADA: "Car", WOWNOW: "", Limi: "Standard" },
} as Record<"3W" | "4W", Record<string, string>>

function FareChart({ b, cols, ops }: {
  b: FareBlock; cols: string[]; ops: Record<string, { logo: string | null; color: string }>
}) {
  const [kind, setKind] = useState<"3W" | "4W">("3W")
  const series = cols.map((o) => {
    const byKm = new Map<number, number>()
    for (const q of b.quotes) if (q.op === o && q.service === MAIN[kind][o]) byKm.set(q.km, Math.min(byKm.get(q.km) ?? Infinity, q.fare))
    return { op: o, service: MAIN[kind][o], pts: [...byKm].sort((x, y) => x[0] - y[0]) }
  }).filter((x) => x.pts.length)
  const avail = series.map((x) => x.op)
  const [on, setOn] = useState<string[]>(avail)
  const shown = series.filter((x) => on.includes(x.op))

  const box = useRef<HTMLDivElement>(null)
  const [W, setW] = useState(800)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])
  const [hover, setHover] = useState<number | null>(null)

  const H = 320, L = 56, R = 120, T = 12, B = 32
  const all = shown.flatMap((x) => x.pts)
  const xMax = Math.max(...all.map((p) => p[0]), 1), yMax = Math.max(...all.map((p) => p[1]), 1)
  const step = yMax > 40000 ? 10000 : yMax > 15000 ? 5000 : 2000
  const yTop = Math.ceil(yMax / step) * step
  const X = (k: number) => L + (k / xMax) * (W - L - R), Y = (v: number) => T + (1 - v / yTop) * (H - T - B)
  const kms = [...new Set(all.map((p) => p[0]))].sort((a, b) => a - b)
  const near = hover == null ? null : kms.reduce((a, k) => (Math.abs(X(k) - hover) < Math.abs(X(a) - hover) ? k : a), kms[0])

  // end labels, nudged apart so they never overlap
  const ends = shown.map((x) => ({ op: x.op, y: Y(x.pts[x.pts.length - 1][1]) })).sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14

  return (
    <div className="mt-12">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-medium">Price by distance <span className="font-normal text-muted-foreground">· quoted fares, before discount</span></h3>
        <div className="flex flex-wrap items-center gap-3">
          <ToggleGroup type="single" size="sm" value={kind} onValueChange={(v) => { if (v) { setKind(v as "3W" | "4W"); setOn(cols) } }}>
            <ToggleGroupItem value="3W">Tuk-tuk</ToggleGroupItem>
            <ToggleGroupItem value="4W">Car</ToggleGroupItem>
          </ToggleGroup>
          <ToggleGroup type="multiple" size="sm" value={on} onValueChange={setOn}>
            {avail.map((o) => (
              <ToggleGroupItem key={o} value={o} className="gap-1.5">
                <OperatorMark logo={ops[o]?.logo ?? null} color={ops[o]?.color ?? "#85858e"} size={14} />{o}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </div>
      </div>
      <div ref={box} className="relative mt-3" onMouseLeave={() => setHover(null)}>
        {shown.length === 0 ? <p className="py-10 text-sm text-muted-foreground">Pick at least one operator.</p> : (
          <svg width={W} height={H} className="block" onMouseMove={(e) => setHover(e.clientX - e.currentTarget.getBoundingClientRect().left)}>
            {Array.from({ length: yTop / step + 1 }, (_, i) => i * step).map((v) => (
              <g key={v}>
                <line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} stroke="#27272a" />
                <text x={L - 8} y={Y(v) + 4} textAnchor="end" fontSize="11" fill="#71717a">{v.toLocaleString("en-US")}</text>
              </g>
            ))}
            {kms.map((k) => (
              <text key={k} x={X(k)} y={H - 10} textAnchor="middle" fontSize="11" fill="#71717a">{k}</text>
            ))}
            <text x={W - R} y={H - 10} textAnchor="start" dx="8" fontSize="11" fill="#71717a">km</text>
            {near != null && <line x1={X(near)} x2={X(near)} y1={T} y2={H - B} stroke="#52525b" strokeDasharray="3 3" />}
            {shown.map((x) => (
              <g key={x.op}>
                <polyline fill="none" stroke={ops[x.op]?.color} strokeWidth={2} strokeLinejoin="round"
                  points={x.pts.map(([k, v]) => `${X(k)},${Y(v)}`).join(" ")} />
                {x.pts.map(([k, v]) => (
                  <circle key={k} cx={X(k)} cy={Y(v)} r={near === k ? 5 : 3.5} fill={ops[x.op]?.color} stroke="#09090b" strokeWidth={2} />
                ))}
              </g>
            ))}
            {ends.map((e) => (
              <text key={e.op} x={W - R + 8} y={e.y + 4} fontSize="12" fill="#d4d4d8">{e.op}</text>
            ))}
          </svg>
        )}
        {near != null && shown.length > 0 && (
          <div className="pointer-events-none absolute top-2 rounded-md border bg-background/95 px-3 py-2 text-xs shadow"
            style={{ left: Math.min(X(near) + 12, W - 190) }}>
            <div className="mb-1 font-medium">{near} km</div>
            {shown.map((x) => ({ x, v: x.pts.find((p) => p[0] === near)?.[1] }))
              .filter((r) => r.v != null).sort((a, b) => a.v! - b.v!)
              .map(({ x, v }) => (
                <div key={x.op} className="flex items-center justify-between gap-4">
                  <span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: ops[x.op]?.color }} />{x.op} <span className="text-muted-foreground">{x.service}</span></span>
                  <span className="tabular-nums">{v!.toLocaleString("en-US")}</span>
                </div>
              ))}
          </div>
        )}
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        Each dot is a real quote; lines join them in distance order. {kind === "3W" ? "Each operator's standard tuk-tuk." : "Each operator's standard 4-seat car."} Hover for the prices at that distance.
      </p>
    </div>
  )
}

// Two vehicles side by side: every quote, the gap, then minimum / base / per km / fit for each.
function Compare({ b, a, c, feeAll }: { b: FareBlock; a: string; c: string; feeAll: number }) {
  const side = (key: string) => {
    const [op, service] = key.split("|")
    const qs = b.quotes.filter((q) => q.op === op && q.service === service)
    const at = new Map<number, number>()
    for (const q of qs) at.set(q.km, Math.min(at.get(q.km) ?? Infinity, q.fare))
    const fee = (b.lists[op] ?? []).find((i) => i.service === service)?.fee ?? feeAll
    const under = qs.filter((q) => q.km < 1).sort((x, y) => x.fare - y.fare)[0]
    const r = fit(qs.filter((q) => q.km >= 1))
    return { op, service, at, min: under ? under.fare - fee : null, base: r.base - fee, perKm: r.perKm, r2: r.r2 }
  }
  const A = side(a), C = side(c)
  const kms = [...new Set([...A.at.keys(), ...C.at.keys()])].sort((x, y) => x - y)
  const n0 = (x: number) => Math.round(x).toLocaleString("en-US")
  const gap = (x: number | null | undefined, y: number | null | undefined) => {
    if (x == null || y == null) return <span className="text-muted-foreground">–</span>
    const g = Math.round(x - y)
    if (g === 0) return <span className="text-muted-foreground">same</span>
    return <>{A.op} {g > 0 ? "+" : "−"}{n0(Math.abs(g))}</>
  }
  const head = (x: typeof A) => <>{x.op}<div className="font-normal text-muted-foreground">{x.service}</div></>
  return (
    <div className="mt-4 overflow-x-auto">
      <table className="text-[13px] tabular-nums">
        <thead>
          <tr className="align-bottom text-xs">
            <th className="py-1 pr-4 text-right font-normal text-muted-foreground">km</th>
            <th className="px-4 py-1 text-right font-medium">{head(A)}</th>
            <th className="px-4 py-1 text-right font-medium">{head(C)}</th>
            <th className="px-4 py-1 text-right font-normal text-muted-foreground">Gap</th>
          </tr>
        </thead>
        <tbody>
          {kms.map((k) => (
            <tr key={k}>
              <td className="py-1 pr-4 text-right">{k}</td>
              <td className="px-4 py-1 text-right">{A.at.has(k) ? n0(A.at.get(k)!) : "–"}</td>
              <td className="px-4 py-1 text-right">{C.at.has(k) ? n0(C.at.get(k)!) : "–"}</td>
              <td className="px-4 py-1 text-right">{gap(A.at.get(k), C.at.get(k))}</td>
            </tr>
          ))}
          {([["Min", A.min, C.min], ["Base", A.base, C.base], ["Per km", A.perKm, C.perKm]] as const).map(([l, x, y], i) => (
            <tr key={l} className={i === 0 ? "border-t" : ""}>
              <td className="py-1 pr-4 text-right font-medium">{l}</td>
              <td className="px-4 py-1 text-right font-medium">{x == null ? "–" : n0(x)}</td>
              <td className="px-4 py-1 text-right font-medium">{y == null ? "–" : n0(y)}</td>
              <td className="px-4 py-1 text-right">{gap(x, y)}</td>
            </tr>
          ))}
          <tr>
            <td className="py-1 pr-4 text-right text-muted-foreground">R²</td>
            <td className="px-4 py-1 text-right text-muted-foreground">{A.r2.toFixed(3)}</td>
            <td className="px-4 py-1 text-right text-muted-foreground">{C.r2.toFixed(3)}</td>
            <td />
          </tr>
        </tbody>
      </table>
      <p className="mt-2 text-xs text-muted-foreground">Gap = {A.op} {A.service} minus {C.op} {C.service}; + means {A.op} is dearer.</p>
    </div>
  )
}
