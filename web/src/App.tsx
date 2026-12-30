import { useEffect, useState } from "react"
import { FareTab } from "@/components/FareTab"
import { PromoMap } from "@/components/PromoMap"
import { RunningNow } from "@/components/RunningNow"
import { StickerSurvey } from "@/components/StickerSurvey"
import { UpdateNotice } from "@/components/UpdateNotice"
import type { DashboardData } from "@/types"

export default function App() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState(false)
  // the hash keeps the tab on refresh (#fare, #sticker)
  const fromHash = () => (["#fare", "#sticker"].includes(location.hash) ? location.hash.slice(1) : "promotion")
  const [tab, setTab] = useState(fromHash)
  const pick = (t: string) => { setTab(t); history.replaceState(null, "", t === "promotion" ? location.pathname + location.search : "#" + t) }

  useEffect(() => {
    fetch(`data.json?t=${Date.now()}`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setData)
      .catch(() => setError(true))
  }, [])

  // a shared link pasted into a tab where the page is already open
  useEffect(() => {
    const go = () => setTab(fromHash())
    window.addEventListener("hashchange", go)
    return () => window.removeEventListener("hashchange", go)
  }, [])

  if (error) return <p className="p-10 text-sm text-muted-foreground">Could not load the data. Refresh to try again.</p>
  if (!data) return null

  const sticker = tab === "sticker" ? data.sticker : undefined
  const shown = tab === "sticker" && !sticker ? "promotion" : tab   // no sticker data in this build

  return (
    <div className="mx-auto max-w-[1400px] px-4 pt-6 pb-16 sm:px-7 sm:pt-10">
      <header className="flex items-center gap-3.5">
        <img src="logo-passapp.png" alt="PassApp" width={40} height={40} className="rounded-[10px]" />
        <div>
          <h1 className="text-xl font-semibold">{sticker ? "Sticker survey" : shown === "fare" ? "Ride-hailing fare" : "Ride-hailing promotions"}</h1>
          <p className="text-[13px] text-muted-foreground">
            {sticker ? `Three-wheelers counted at fixed roadside points, to ${sticker.to}` : `Updated ${data.updated} · posts collected to ${data.latestPost}`}
          </p>
        </div>
      </header>

      <nav className="mt-8 flex gap-1 border-b">
        {[["promotion", "Promotion"], ["fare", "Fare"], ...(data.sticker ? [["sticker", "Sticker survey"]] : [])].map(([k, label]) => (
          <button key={k} onClick={() => pick(k)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${shown === k ? "border-foreground font-medium" : "border-transparent text-muted-foreground hover:text-foreground"}`}>
            {label}
          </button>
        ))}
      </nav>

      {shown === "promotion" ? (<>
        <RunningNow data={data} />
        <PromoMap data={data} />
      </>) : sticker ? <StickerSurvey data={data} s={sticker} /> : <FareTab data={data} />}

      {shown === "promotion" && <footer className="mt-14 text-xs text-muted-foreground">{data.footer}</footer>}
      <UpdateNotice build={data.build} />
    </div>
  )
}
