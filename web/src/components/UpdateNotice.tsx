import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"

// Checks version.json every 5 minutes and when the tab comes back into view.
// If a newer build has been published, offers a refresh that bypasses the cache.
export function UpdateNotice({ build }: { build: string }) {
  const [latest, setLatest] = useState<string | null>(null)

  useEffect(() => {
    const check = async () => {
      try {
        const r = await fetch(`version.json?t=${Date.now()}`, { cache: "no-store" })
        const v = await r.json()
        if (v.build && v.build !== build) setLatest(v.build)
      } catch {
        /* offline: try again later */
      }
    }
    const id = setInterval(check, 5 * 60 * 1000)
    const onVisible = () => !document.hidden && check()
    document.addEventListener("visibilitychange", onVisible)
    return () => {
      clearInterval(id)
      document.removeEventListener("visibilitychange", onVisible)
    }
  }, [build])

  if (!latest) return null
  return (
    <div className="fixed bottom-6 left-1/2 z-20 flex -translate-x-1/2 items-center gap-3.5 rounded-lg border bg-popover py-2.5 pr-3 pl-4 text-[13px] shadow-2xl">
      New update available
      <Button size="sm" onClick={() => (location.href = `${location.pathname}?v=${latest}`)}>
        Refresh
      </Button>
    </div>
  )
}
