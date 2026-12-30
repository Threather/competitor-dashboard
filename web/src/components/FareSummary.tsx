import { useState } from "react"
import { ChevronDown } from "lucide-react"
import type { DashboardData, FareByOp, FareDaily } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Daily survey: every operator's fare with the gap to PassApp. Data from fare_compare.py.
const n = (x: number) => x.toLocaleString("en-US")
const signed = (x: number) => (x > 0 ? "+" : x < 0 ? "−" : "") + n(Math.abs(x))
const VEHICLES = ["2W", "3W", "4W"] as const
type Mark = (o: string) => { logo: string | null; color: string }

export function FareSummary({ data, f }: { data: DashboardData; f: FareDaily }) {
  const mark: Mark = (o) => {
    const x = data.operators.find((y) => y.name === o)
    return { logo: x?.logo ?? null, color: x?.color ?? "#85858e" }
  }
  return (
    <section className="mt-11">
      <Position f={f} mark={mark} />
      {f.changes && <Changes f={f} c={f.changes} mark={mark} />}
    </section>
  )
}

const th = "pl-3 pr-1 py-2 text-right font-normal whitespace-nowrap"
const td = "pl-3 pr-1 py-1.5 text-right tabular-nums whitespace-nowrap"

function Fare({ by, op }: { by: FareByOp; op: string }) {
  const v = by[op], us = by.PassApp
  const gap = v == null || us == null || op === "PassApp" ? null : v - us
  return (
    <>
      {v == null ? <span className="text-muted-foreground/50">–</span> : <span className={op === "PassApp" ? "font-semibold" : ""}>{n(v)}</span>}
      {/* fixed width, so the prices line up down the column */}
      <span title="Gap to PassApp" className={`${slot} text-xs ${!gap ? "text-muted-foreground" : gap > 0 ? "text-emerald-400" : "text-red-400"}`}>{gap != null && `(${signed(gap)})`}</span>
    </>
  )
}
const slot = "ml-1.5 inline-block w-12 text-left"

function Name({ op, mark }: { op: string; mark: Mark }) {
  return <span className="inline-flex items-center gap-2 whitespace-nowrap"><OperatorMark {...mark(op)} />{op}</span>
}

function Source({ url, name }: { url: string; name: string }) {
  return (
    <a href={url} target="_blank" rel="noreferrer" title={`Open the ${name} spreadsheet`}
      className="ml-2.5 text-xs font-normal text-foreground/60 underline decoration-foreground/25 underline-offset-4 hover:text-foreground hover:decoration-foreground">
      Source ↗
    </a>
  )
}

// Phones and small windows: the trip on its own line and the gap under the price, so every company fits.
function Narrow({ g, ops, mark }: { g: { name: string; source?: string; rows: FareDaily["position"]["pp"] }; ops: string[]; mark: Mark }) {
  return (
    <div className="lg:hidden">
      <p className="bg-muted/40 px-3 pt-2.5 text-sm font-semibold">{g.name}{g.source && <Source url={g.source} name={g.name} />}</p>
      <table className="w-full table-fixed text-xs">
        <colgroup><col className="w-9" />{ops.map((o) => <col key={o} />)}</colgroup>
        <thead>
          <tr className="border-b border-foreground/25 bg-muted/40">
            <th />
            {ops.map((o) => (
              <th key={o} className="px-0.5 py-2 text-[10px] font-normal">
                <span className="flex flex-col items-center gap-1"><OperatorMark {...mark(o)} />{o}</span>
              </th>
            ))}
          </tr>
        </thead>
        {g.rows.map((b) => (
          <tbody key={b.name} className="border-b last:border-0">
            <tr><td colSpan={ops.length + 1} className="px-3 pt-2.5 pb-1 font-medium">{b.name}</td></tr>
            {VEHICLES.filter((v) => Object.values(b[v]).some((x) => x != null)).map((v) => (
              <tr key={v} className="align-top">
                <td className="pt-1 pb-1.5 pl-3 font-medium">{v}</td>
                {ops.map((o) => {
                  const x = b[v][o], us = b[v].PassApp
                  const gap = x == null || us == null || o === "PassApp" ? null : x - us
                  return (
                    <td key={o} className="pt-1 pb-1.5 text-center tabular-nums">
                      {x == null ? <span className="text-muted-foreground/50">–</span> : <span className={o === "PassApp" ? "font-semibold" : ""}>{n(x)}</span>}
                      {gap != null && <div className={`text-[10px] ${!gap ? "text-muted-foreground" : gap > 0 ? "text-emerald-400" : "text-red-400"}`}>{signed(gap)}</div>}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  )
}

// Three bordered tables, each with its own company header. Fixed column widths keep them lined up.
// Trips down with a line per vehicle, companies across.
function Position({ f, mark }: { f: FareDaily; mark: Mark }) {
  const groups = [
    { name: "Phnom Penh", source: f.source.pp, rows: f.position.pp },
    { name: "Provinces, 5 km", source: f.source.province, rows: f.position.province },
    { name: "Techo airport", source: f.source.airport, rows: f.position.airport },
  ]
  const ops = ["PassApp", "Grab", "TADA", "WOWNOW", "Limi"]
  return (
    <div className="max-w-[1000px]">
      <h2 className="mb-4 text-base font-semibold">Fares on {f.date}, {f.time}</h2>
      <div className="space-y-6">
        {groups.map((g) => (
          <div key={g.name} className="overflow-hidden rounded-lg border border-foreground/25">
            <Narrow g={g} ops={ops} mark={mark} />
            <table className="hidden w-full table-fixed text-sm lg:table">
              <colgroup>
                <col className="w-[17%]" /><col className="w-[6%]" />
                {ops.map((o) => <col key={o} />)}
              </colgroup>
              <thead>
                <tr className="border-b border-foreground/25 bg-muted/40">
                  <th colSpan={2} className="py-2.5 pl-4 text-left font-semibold whitespace-nowrap">{g.name}{g.source && <Source url={g.source} name={g.name} />}</th>
                  {ops.map((o) => <th key={o} className={th}><Name op={o} mark={mark} /><span className={slot} /></th>)}
                </tr>
              </thead>
              {g.rows.map((b) => {
                const vs = VEHICLES.filter((v) => Object.values(b[v]).some((x) => x != null))
                return (
                  <tbody key={b.name} className="border-b last:border-0 hover:bg-muted/40">
                    {vs.map((v, i) => (
                      <tr key={v}>
                        {i === 0 && <td rowSpan={vs.length} className="py-1.5 pr-2 pl-4 align-top whitespace-nowrap">{b.name}</td>}
                        <td className="py-1 font-medium">{v}</td>
                        {ops.map((o) => <td key={o} className={td}><Fare by={b[v]} op={o} /></td>)}
                      </tr>
                    ))}
                  </tbody>
                )
              })}
            </table>
          </div>
        ))}
      </div>
    </div>
  )
}

// The daily update in words, written by fare_compare.py from the same numbers.
function Message({ title, lines }: { title: string; lines: string[] }) {
  const [label, setLabel] = useState("Copy")
  const copy = () => navigator.clipboard.writeText([title, ...lines.map((l) => `• ${l}`)].join("\n"))
    .then(() => setLabel("Copied"), () => setLabel("Could not copy"))
    .then(() => setTimeout(() => setLabel("Copy"), 2000))
  return (
    <div className="mb-6 rounded-lg border border-foreground/25 px-4 py-3.5 text-sm">
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="font-semibold">{title}</h3>
        <button onClick={copy} className="cursor-pointer text-xs text-foreground/60 underline decoration-foreground/25 underline-offset-4 hover:text-foreground">{label}</button>
      </div>
      <ul className="mt-2 list-disc space-y-1.5 pl-4 leading-relaxed marker:text-foreground/50">
        {lines.map((l) => <li key={l}>{l}</li>)}
      </ul>
    </div>
  )
}

// Every price change since the survey before, biggest first; closed until clicked. Colours as above: green = a rival got dearer.
function Changes({ f, c, mark }: { f: FareDaily; c: NonNullable<FareDaily["changes"]>; mark: Mark }) {
  const [open, setOpen] = useState(false)
  const tone = (i: { op: string; change: number }) => (i.op === "PassApp" ? "" : i.change > 0 ? "text-emerald-400" : "text-red-400")
  const short = (d: string) => d.replace(/ \d{4}$/, "")
  return (
    <div className="mt-6 max-w-[1000px]">
      {c.message.length > 0 && <Message title={`Fare update, ${short(f.date)} vs ${short(c.from)}`} lines={c.message} />}
      <button aria-expanded={open} onClick={() => setOpen(!open)}
        className="flex w-full cursor-pointer items-center justify-between rounded-lg border border-foreground/25 bg-muted/40 px-4 py-2.5 text-left text-sm font-semibold hover:bg-muted">
        <span>Fare changes since {c.from}<span className="ml-2.5 font-normal text-foreground/70">{c.items.length}</span></span>
        <ChevronDown className={`size-4 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && <div className="mt-3">
      {c.fromTime !== f.time && <p className="mb-3 text-[13px]">Collected at different times: {c.fromTime} then, {f.time} now.</p>}
      {!c.items.length ? <p className="text-sm">No fare changed.</p> : (
        <div className="overflow-hidden rounded-lg border border-foreground/25">
          <ul className="text-xs md:hidden">
            {c.items.map((i) => (
              <li key={i.route + i.vehicle + i.op + i.service} className="flex items-center justify-between gap-3 border-b px-3 py-2.5 last:border-0">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-x-1.5">
                    <Name op={i.op} mark={mark} /><span className="ml-1 font-medium">{i.vehicle}</span><span className="text-foreground/70">{i.service}</span>
                  </div>
                  <div className="mt-1 text-foreground/70">{i.place}</div>
                </div>
                <div className="shrink-0 text-right tabular-nums">
                  <div>{n(i.from)} → <span className="font-semibold">{n(i.to)}</span></div>
                  <div className={`mt-1 font-medium ${tone(i)}`}>{signed(i.change)}</div>
                </div>
              </li>
            ))}
          </ul>
          <table className="hidden w-full table-fixed text-sm md:table">
            <colgroup><col className="w-[23%]" /><col className="w-[15%]" /><col className="w-[29%]" /><col /><col /><col /></colgroup>
            <thead>
              <tr className="border-b border-foreground/25 bg-muted/40 text-left">
                <th className="py-2.5 pl-4 font-semibold">Trip</th>
                <th className="py-2.5 font-semibold">Company</th>
                <th className="py-2.5 font-semibold">Vehicle</th>
                <th className="py-2.5 text-right font-semibold">{short(c.from)}</th>
                <th className="py-2.5 text-right font-semibold">{short(f.date)}</th>
                <th className="py-2.5 pr-4 text-right font-semibold">Change</th>
              </tr>
            </thead>
            <tbody>
              {c.items.map((i) => (
                <tr key={i.route + i.vehicle + i.op + i.service} className="border-b last:border-0 hover:bg-muted/40">
                  <td className="py-2 pl-4 whitespace-nowrap">{i.place}</td>
                  <td className="py-2"><Name op={i.op} mark={mark} /></td>
                  <td className="py-2 whitespace-nowrap"><span className="font-medium">{i.vehicle}</span> <span className="ml-1.5 text-foreground/70">{i.service}</span></td>
                  <td className="py-2 text-right tabular-nums">{n(i.from)}</td>
                  <td className="py-2 text-right font-semibold tabular-nums">{n(i.to)}</td>
                  <td className={`py-2 pr-4 text-right font-medium tabular-nums ${tone(i)}`}>{signed(i.change)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      </div>}
    </div>
  )
}
