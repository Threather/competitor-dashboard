import { useEffect, useMemo, useRef, useState } from "react"
import L from "leaflet"
import "leaflet/dist/leaflet.css"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import type { DashboardData, MapLine, MapRule } from "@/types"
import { OperatorMark } from "./OperatorMark"

// Map of location-limited promotions + "if I ride now, who is cheapest".
// Every rule comes from build_dashboard.py (map_data.py); here only price - discount for the trip picked.
const DAY = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
const n = (x: number) => Math.round(x).toLocaleString("en-US")
const ANY = "__anywhere"

export function PromoMap({ data, mapOnly, title }: { data: DashboardData; mapOnly?: boolean; title?: string }) {
  const m = data.map
  const ops = Object.fromEntries(data.operators.map((o) => [o.name, o]))
  const color = (op: string) => ops[op]?.color ?? "#85858e"
  const today = new Date().getDay()
  const [tier, setTier] = useState<"3W" | "4W">("3W")
  const [dest, setDest] = useState(ANY)
  const [kmMin, kmMax] = m.fares.km
  const [km, setKm] = useState(Math.min(5, kmMax))
  const [day, setDay] = useState(today)
  const [isNew, setIsNew] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerRef = useRef<L.LayerGroup | null>(null)
  // map filters: running / ended / all, and which operators (PassApp first)
  const mapOps = data.operators.map((o) => o.name).filter((o) =>
    m.places.some((p) => p.lines.some((l) => l.op === o)) || m.provinces.some((v) => v.promos.some((l) => l.op === o)))
  const [show, setShow] = useState<"running" | "ended" | "all">("all")
  const [opsOn, setOpsOn] = useState<string[]>(mapOps)

  const cityPlaces = m.places.filter((p) => p.active && !p.province && !/Airport/.test(p.name))   // airports are beyond the measured 10 km

  useEffect(() => {
    if (!box.current || mapRef.current) return
    const map = L.map(box.current, { scrollWheelZoom: false }).setView([11.56, 104.92], 12)
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap", maxZoom: 19, className: "map-dark",
    }).addTo(map)
    map.on("click focus", () => map.scrollWheelZoom.enable())
    map.on("mouseout", () => map.scrollWheelZoom.disable())
    map.attributionControl.setPrefix(false)   // drop the Leaflet flag; OSM credit is required, keep it small
    mapRef.current = map
    layerRef.current = L.layerGroup().addTo(map)
    return () => { map.remove(); mapRef.current = null }
  }, [])

  // pins and circles, redrawn when a map filter changes
  useEffect(() => {
    const layer = layerRef.current
    if (!layer) return
    layer.clearLayers()
    const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
    const keep = (l: MapLine) => opsOn.includes(l.op) && (show === "all" || l.active === (show === "running"))
    const line = (l: MapLine) => `<div style="opacity:${l.active ? 1 : 0.55}">${esc(l.text)}</div>`
    const lead = (ls: MapLine[]) => (ls.find((l) => l.active) ?? ls[0]).op
    const pins = m.places.map((p) => ({ ...p, lines: p.lines.filter(keep) })).filter((p) => p.lines.length)
      .map((p) => ({ ...p, active: p.lines.some((l) => l.active) }))
    // running = bright, ended only = dark; ended pins sit underneath
    for (const p of pins.sort((a, b) => Number(a.active) - Number(b.active))) {
      L.marker(p.ll, {
        zIndexOffset: p.active ? 1000 : 0,
        icon: L.divIcon({ className: "", html: p.active ? `<div class="map-pin" style="background:${color(lead(p.lines))}"></div>` : `<div class="map-pin off" style="border-color:${color(lead(p.lines))}"></div>`, iconSize: [16, 16], iconAnchor: [8, 8] }),
      }).addTo(layer).bindPopup(`<b>${esc(p.name)}</b>${p.lines.map(line).join("")}`)
        .on("click", () => p.active && !p.province && !/Airport/.test(p.name) && setDest(p.name))
    }
    for (const v of m.provinces) {
      const ls = v.promos.filter(keep)
      if (!ls.length) continue
      // a small label instead of a circle: marks the province without covering the pins (Kevin, 10 Dec)
      const live = ls.filter((l) => l.active)
      const dots = [...new Set((live.length ? live : ls).map((l) => l.op))]
        .map((o) => `<i style="background:${color(o)}"></i>`).join("")
      const n = live.length ? `${live.length} province-wide offer${live.length > 1 ? "s" : ""}` : "ended offers"
      L.marker(v.ll, {
        zIndexOffset: 2000,
        icon: L.divIcon({ className: "", iconSize: undefined, iconAnchor: [0, 34],
          html: `<div class="prov-tag${live.length ? "" : " off"}">${dots}<b>${esc(v.name)}</b> · ${n}</div>` }),
      }).addTo(layer).bindPopup(`<b>${esc(v.name)}</b> · whole province${ls.map(line).join("")}`)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m, show, opsOn])

  const rows = useMemo(() => {
    const place = m.places.find((p) => p.name === dest)
    const ok = (r: MapRule) =>
      r.tiers.includes(tier) && (!r.newOnly || isNew) && (!r.days || r.days.includes(day)) &&
      (!r.where || (place != null && (r.where.startsWith("kind:") ? place.kind === r.where.slice(5) : r.where.startsWith("names:") ? r.where.slice(6).split("|").includes(place.name) : r.where === place.name)))
    return ["PassApp", "Grab", "TADA"].map((op) => {
      const f = m.fares[tier][op]
      if (!f) return { op, price: null as number | null, net: Infinity, best: null as null | (MapRule & { off: number }) }
      const price = Math.round((f.base + f.perKm * km) / 100) * 100
      let best: (MapRule & { off: number }) | null = null
      for (const r of m.rules.filter((r) => r.op === op && ok(r))) {
        const own = place && r.byPlace?.[place.name]   // partner places each print their own terms
        const cap = own ? own.cap : r.cap
        const pct = own ? own.pct : r.pct
        const off = Math.min(price, r.flat ?? Math.min((price * (pct ?? 0)) / 100, cap ?? Infinity))
        if (!best || off > best.off) best = { ...r, cap, pct, uses: own ? `${own.uses} uses` : r.uses, off }
      }
      return { op, price, net: price - (best?.off ?? 0), best }
    }).sort((a, b) => a.net - b.net)
  }, [m, tier, dest, km, day, isNew])
  const cheapest = rows[0]?.net

  const pick = (name: string) => {
    setDest(name)
    const p = m.places.find((x) => x.name === name)
    if (p && mapRef.current) mapRef.current.setView(p.ll, 15)
  }
  const sel = "h-9 flex-1 rounded-md border bg-transparent px-2 text-sm"

  return (
    <section className="mt-14">
      <h2 className="mb-3 text-[13px] font-medium text-muted-foreground">{title ?? "Where promotions apply, and who is cheapest if I ride now"}</h2>
      <div className={mapOnly ? "" : "grid gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]"}>
        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <ToggleGroup type="single" size="sm" value={show} onValueChange={(v) => v && setShow(v as typeof show)}>
              <ToggleGroupItem value="all">All</ToggleGroupItem>
              <ToggleGroupItem value="running">Running</ToggleGroupItem>
              <ToggleGroupItem value="ended">Ended</ToggleGroupItem>
            </ToggleGroup>
            <ToggleGroup type="multiple" size="sm" value={opsOn} onValueChange={(v) => setOpsOn(v)}>
              {mapOps.map((o) => (
                <ToggleGroupItem key={o} value={o} className="gap-1.5">
                  <OperatorMark logo={ops[o]?.logo ?? null} color={color(o)} size={14} />{o}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>
          <div ref={box} className="h-[380px] overflow-hidden rounded-lg border lg:h-[540px]" />
          <p className="mt-2 text-xs text-muted-foreground">Pin = trips to that place · label = a whole-province offer · filled = running, ring = ended. Click for the offer.</p>
        </div>

        {!mapOnly && <div className="rounded-lg border p-4">
          <div className="grid gap-3 text-sm">
            <Row label="Vehicle">
              <ToggleGroup type="single" size="sm" value={tier} onValueChange={(v) => v && setTier(v as "3W" | "4W")}>
                <ToggleGroupItem value="3W">Tuk-tuk</ToggleGroupItem>
                <ToggleGroupItem value="4W">Car</ToggleGroupItem>
              </ToggleGroup>
            </Row>
            <Row label="Going to">
              <select className={sel} value={dest} onChange={(e) => pick(e.target.value)}>
                <option value={ANY}>Anywhere in Phnom Penh</option>
                {cityPlaces.map((p) => <option key={p.name} value={p.name}>{p.name}</option>)}
              </select>
            </Row>
            <Row label="Distance">
              <input type="range" min={kmMin} max={kmMax} step={0.5} value={km} onChange={(e) => setKm(+e.target.value)} className="flex-1 accent-[#E0910F]" />
              <span className="w-14 text-right tabular-nums">{km} km</span>
            </Row>
            <Row label="Day">
              <select className={sel} value={day} onChange={(e) => setDay(+e.target.value)}>
                {DAY.map((d, i) => <option key={d} value={i}>{d}{i === today ? " (today)" : ""}</option>)}
              </select>
            </Row>
            <Row label="Rider">
              <ToggleGroup type="single" size="sm" value={isNew ? "new" : "old"} onValueChange={(v) => v && setIsNew(v === "new")}>
                <ToggleGroupItem value="old">Existing</ToggleGroupItem>
                <ToggleGroupItem value="new">New to the app</ToggleGroupItem>
              </ToggleGroup>
            </Row>
          </div>

          <div className="mt-4 grid gap-2">
            {rows.map((r) => (
              <div key={r.op} className={`grid grid-cols-[1fr_auto] gap-x-3 rounded-lg border px-3 py-2.5 ${r.net === cheapest && r.price != null ? "bg-muted/40" : ""}`}>
                <div className="flex items-center gap-2 font-medium">
                  <OperatorMark logo={ops[r.op]?.logo ?? null} color={color(r.op)} />
                  {r.op}
                  {r.net === cheapest && r.price != null && <span className="text-xs font-normal text-green-400">Cheapest</span>}
                </div>
                <div className="text-right text-xl font-semibold whitespace-nowrap tabular-nums">
                  {r.price == null ? <span className="text-sm font-normal text-muted-foreground">price not collected</span> : `${n(r.net)} riel`}
                </div>
                {r.price != null && (<>
                  <div className="text-xs text-muted-foreground">
                    {r.best
                      ? `${r.best.code} · ${r.best.flat ? n(r.best.flat) + " off" : `${r.best.pct}% off, max ${n(r.best.cap ?? 0)}`} ${r.best.uses ? ` · ${r.best.uses}` : ""} · ${r.best.ends ? `ends ${r.best.ends}` : "no end date printed"}`
                      : "No promotion for this trip"}
                  </div>
                  <div className="text-right text-xs whitespace-nowrap text-muted-foreground">
                    {r.best ? `${n(r.price)} − ${n(r.best.off)}` : ""}
                  </div>
                </>)}
              </div>
            ))}
          </div>

          <p className="mt-3 text-xs text-muted-foreground">
            Prices from {Object.values(m.fares[tier])[0]?.src} quotes in Phnom Penh, before discount.
          </p>
        </div>}
      </div>

      {!mapOnly && (m.unmapped.length > 0 || m.unplaced.length > 0) && (
        <details className="mt-3 text-xs text-muted-foreground">
          <summary className="cursor-pointer">Not on the map yet · {m.unmapped.length + m.unplaced.length}</summary>
          <p className="mt-2">PassApp partner places still without a location, and other place-limited codes:</p>
          <div className="mt-1 columns-1 gap-6 sm:columns-3">
            {[...m.unmapped, ...m.unplaced].map((x) => <div key={x}>{x}</div>)}
          </div>
        </details>
      )}
    </section>
  )
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="w-20 shrink-0 text-muted-foreground">{label}</span>
      {children}
    </div>
  )
}
