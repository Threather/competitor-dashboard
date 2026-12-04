import type { Gap } from "@/types"
import { OperatorMark } from "./OperatorMark"

export function EndedGaps({ gaps }: { gaps: Gap[] }) {
  return (
    <section className="mt-11">
      <h2 className="mb-3 text-[13px] font-medium text-muted-foreground">Ended, not replaced</h2>
      <ul className="border-t">
        {gaps.length === 0 && (
          <li className="py-2.5 text-[13px] text-muted-foreground">Every code that ended has been replaced.</li>
        )}
        {gaps.map((g) => (
          <li
            key={g.op + g.name}
            className="grid grid-cols-[1fr_auto] gap-3 border-b py-2.5 text-[13px] sm:grid-cols-[110px_1fr_auto]"
          >
            <span className="flex items-center gap-2 text-foreground/80">
              <OperatorMark logo={g.logo} color={g.color} />
              {g.op}
            </span>
            <span className="font-mono text-foreground/75 max-sm:col-span-2 max-sm:row-start-2">{g.name}</span>
            <span className="text-muted-foreground">Ended {g.ended}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
