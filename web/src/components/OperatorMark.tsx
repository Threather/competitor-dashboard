// Operator logo, or a coloured dot when we have no logo for it.
export function OperatorMark({ logo, color, size = 16 }: { logo: string | null; color: string; size?: number }) {
  if (logo) {
    return <img src={logo} alt="" width={size} height={size} className="shrink-0 rounded-[4px]" />
  }
  return <span className="inline-block size-[7px] shrink-0 rounded-full" style={{ background: color }} />
}
