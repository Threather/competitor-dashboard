import { useEffect, useState } from "react"
import { EndedGaps } from "@/components/EndedGaps"
import { RunningNow } from "@/components/RunningNow"
import { SavingStrip } from "@/components/SavingStrip"
import { UpdateNotice } from "@/components/UpdateNotice"
import type { DashboardData } from "@/types"

export default function App() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    fetch(`data.json?t=${Date.now()}`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setData)
      .catch(() => setError(true))
  }, [])

  if (error) return <p className="p-10 text-sm text-muted-foreground">Could not load the data. Refresh to try again.</p>
  if (!data) return null

  return (
    <div className="mx-auto max-w-[1400px] px-4 pt-6 pb-16 sm:px-7 sm:pt-10">
      <header className="flex items-center gap-3.5">
        <img src="logo-passapp.png" alt="PassApp" width={40} height={40} className="rounded-[10px]" />
        <div>
          <h1 className="text-xl font-semibold">Ride-hailing promotions</h1>
          <p className="text-[13px] text-muted-foreground">
            Updated {data.updated} · posts collected to {data.latestPost}
          </p>
        </div>
      </header>

      <div className="mt-11">
        <SavingStrip data={data} />
      </div>
      <RunningNow data={data} />
      <EndedGaps gaps={data.gaps} />

      <footer className="mt-14 text-xs text-muted-foreground">{data.footer}</footer>
      <UpdateNotice build={data.build} />
    </div>
  )
}
