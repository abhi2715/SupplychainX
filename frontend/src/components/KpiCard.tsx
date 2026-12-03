import type { LucideIcon } from 'lucide-react'

type Tone = 'primary' | 'ok' | 'warn' | 'bad'
const TONES: Record<Tone, string> = {
  primary: 'text-secondary bg-primary/15', ok: 'text-ok bg-ok/15', warn: 'text-warn bg-warn/15', bad: 'text-bad bg-bad/15',
}

export default function KpiCard({ label, value, hint, icon: Icon, tone = 'primary' }: {
  label: string; value: string; hint?: string; icon: LucideIcon; tone?: Tone
}) {
  return (
    <div className="card flex items-start justify-between gap-3 p-4">
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted">{label}</p>
        <p className="mt-1 truncate text-2xl font-semibold tracking-tight">{value}</p>
        {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
      </div>
      <span className={`rounded-lg p-2 ${TONES[tone]}`}><Icon className="size-4" /></span>
    </div>
  )
}

export const KpiGrid = ({ children }: { children: React.ReactNode }) => (
  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">{children}</div>
)
