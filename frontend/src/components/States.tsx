import { AlertTriangle, Inbox, Loader2 } from 'lucide-react'
import type { ReactNode } from 'react'

export const Loading = () => (
  <div className="flex min-h-40 items-center justify-center gap-2 text-sm text-muted" role="status">
    <Loader2 className="size-4 animate-spin" /> Loading…
  </div>
)

export const Empty = ({ message = 'No data to show for the current selection.' }) => (
  <div className="flex min-h-40 flex-col items-center justify-center gap-2 text-sm text-muted">
    <Inbox className="size-5" /> {message}
  </div>
)

export const ErrorMessage = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="flex items-center gap-3 rounded-lg border border-bad/40 bg-bad/10 p-4 text-sm" role="alert">
    <AlertTriangle className="size-4 shrink-0 text-bad" />
    <span className="flex-1">{message}</span>
    {onRetry && <button className="btn" onClick={onRetry}>Retry</button>}
  </div>
)

/** Standard loading / error / content switch for one API resource. */
export function Async<T>({ state, children }: {
  state: { data?: T; error?: string; loading: boolean; reload: () => void }
  children: (data: T) => ReactNode
}) {
  if (state.error) return <ErrorMessage message={state.error} onRetry={state.reload} />
  if (state.data === undefined) return <Loading />
  return <div className={state.loading ? 'opacity-60 transition-opacity' : ''}>{children(state.data)}</div>
}
