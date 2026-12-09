import { useServerWaking } from '../utils/serverStatus'

// A small notice while the sleeping API starts up, so a slow first load isn't a frozen page.
export default function WakingNotice() {
  const waking = useServerWaking()
  if (!waking) return null
  return (
    <div
      role="status"
      className="fixed inset-x-0 bottom-4 z-50 mx-auto flex w-fit max-w-[calc(100%-2rem)] items-center gap-3 rounded-xl border border-line-strong bg-surface-2 px-4 py-3 text-sm text-fg shadow-xl shadow-black/30"
    >
      <span className="h-2 w-2 shrink-0 animate-pulse rounded-full bg-accent motion-reduce:animate-none" aria-hidden="true" />
      <span>
        <strong className="font-medium">Waking up the server…</strong>{' '}
        <span className="text-fg-muted">It sleeps when idle and takes up to a minute to start.</span>
      </span>
    </div>
  )
}
