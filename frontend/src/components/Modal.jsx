import { useEffect, useRef } from 'react'

// A large detail view built on the native <dialog>: it traps focus, closes on Esc
// and returns focus to whatever opened it.
export default function Modal({ open, title, subtitle, onClose, children }) {
  const ref = useRef(null)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  useEffect(() => {
    if (!open) return
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = previous
    }
  }, [open])

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === ref.current) onClose()
      }}
      aria-labelledby="modal-title"
      className="m-auto max-h-[92vh] w-[min(64rem,94vw)] overflow-hidden rounded-2xl border border-line-strong bg-[#141133]/90 p-0 text-fg shadow-2xl shadow-[#7c4dff]/20 backdrop-blur-2xl backdrop:bg-[#0b0a1f]/70 backdrop:backdrop-blur-md open:animate-pop"
    >
      {open && (
        <div className="flex max-h-[92vh] flex-col">
          <header className="flex items-start justify-between gap-6 border-b border-line px-6 py-5 sm:px-8">
            <div>
              <h2 id="modal-title" className="font-serif text-2xl text-fg">
                {title}
              </h2>
              {subtitle && <p className="mt-1 text-sm text-fg-subtle">{subtitle}</p>}
            </div>
            <button
              type="button"
              onClick={onClose}
              autoFocus
              className="rounded-lg border border-line-strong px-3 py-1.5 text-sm text-fg-muted hover:bg-surface-2 hover:text-fg focus-visible:ring-2 focus-visible:ring-accent/50 focus-visible:outline-none"
            >
              Close
            </button>
          </header>
          <div className="overflow-y-auto px-6 py-6 sm:px-8">{children}</div>
        </div>
      )}
    </dialog>
  )
}
