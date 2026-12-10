import { useEffect } from 'react'

// A short message at the bottom of the screen, with an optional action ("Undo"). It goes
// after 8 seconds; the same change can still be undone afterwards from the expense's row.
// Screen readers announce it politely.
export default function Toast({ toast, onDismiss }) {
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(onDismiss, 8000)
    return () => clearTimeout(timer)
  }, [toast, onDismiss])

  return (
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-5 z-50 flex justify-center px-4">
      {toast && (
        <div className="pointer-events-auto flex max-w-md items-center gap-4 rounded-xl border border-line-strong bg-surface px-4 py-3 text-sm text-fg shadow-xl shadow-black/25">
          <span className="min-w-0 flex-1">{toast.message}</span>
          {toast.action && (
            <button
              type="button"
              onClick={() => {
                toast.action.run()
                onDismiss()
              }}
              className="shrink-0 rounded-md px-2 py-1 font-medium text-accent hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent"
            >
              {toast.action.label}
            </button>
          )}
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss"
            className="shrink-0 rounded-md px-1.5 text-fg-subtle hover:text-fg focus-visible:outline-2 focus-visible:outline-accent"
          >
            ×
          </button>
        </div>
      )}
    </div>
  )
}
