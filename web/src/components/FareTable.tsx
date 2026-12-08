import { useMemo, useState } from "react"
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
    <div className="mt-12 max-w-3xl text-sm">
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

      <div className="mt-6 flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground">Worked example</span>
        <select value={pick} onChange={(e) => setPick(e.target.value)} className="h-8 rounded-md border bg-transparent px-2">
          {pairs.map((p) => <option key={p} value={p}>{p.replace("|", " · ")}</option>)}
        </select>
      </div>
      {r.xs.length >= 2 && (
        <div className="mt-3 overflow-x-auto">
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
