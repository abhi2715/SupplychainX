const GREEN = 'text-ok border-ok/40 bg-ok/10'
const AMBER = 'text-warn border-warn/40 bg-warn/10'
const RED = 'text-bad border-bad/40 bg-bad/10'
const BLUE = 'text-secondary border-primary/40 bg-primary/10'

const STYLES: Record<string, string> = {
  HIGH: RED, MEDIUM: AMBER, LOW: GREEN,
  Delivered: GREEN, 'In Transit': BLUE, Pending: AMBER, Overdue: RED, 'Delivered late': AMBER,
  Excellent: GREEN, Good: BLUE, Watch: AMBER, Poor: RED, Overstock: AMBER,
}

/** Colour is never the only signal: the label is always shown. */
export default function StatusBadge({ value, label }: { value: string; label?: string }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${STYLES[value] ?? BLUE}`}>
      {label ?? value}
    </span>
  )
}
