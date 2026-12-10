import { CalendarCheck } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { merchantKey, scopeText } from '../utils/expected'

const SCOPES = ['this', 'merchant', 'category']

// "Mark as expected": a small popover with an optional label and three choices
// (just this one, always for the merchant, always for the category).
// It uses the native popover (the top layer), so it is never clipped by a scrolling table
// or hidden behind a dialog; Esc and clicking outside close it, and focus goes back to the
// button. `compact` shows an icon-sized button for dense rows.
export default function ExpectedMenu({ expense, onMark, compact = false }) {
  const popoverId = useId()
  const labelId = useId()
  const buttonRef = useRef(null)
  const popoverRef = useRef(null)
  const inputRef = useRef(null)
  const [label, setLabel] = useState('')

  // Place the popover under the button (or above it when there is no room below).
  useEffect(() => {
    const popover = popoverRef.current
    if (!popover) return
    function place(event) {
      if (event.newState !== 'open') return
      const button = buttonRef.current.getBoundingClientRect()
      const width = Math.min(288, window.innerWidth - 16)
      const left = Math.min(Math.max(8, button.right - width), window.innerWidth - width - 8)
      popover.style.width = `${width}px`
      popover.style.left = `${left}px`
      const below = button.bottom + 6
      const height = popover.offsetHeight || 220
      popover.style.top = `${below + height > window.innerHeight - 8 ? Math.max(8, button.top - height - 6) : below}px`
    }
    function focusField(event) {
      if (event.newState === 'open') inputRef.current?.focus()
    }
    popover.addEventListener('beforetoggle', place)
    popover.addEventListener('toggle', focusField)
    return () => {
      popover.removeEventListener('beforetoggle', place)
      popover.removeEventListener('toggle', focusField)
    }
  }, [])

  function choose(scope) {
    popoverRef.current?.hidePopover()
    onMark(expense, scope, label.trim())
    setLabel('')
  }

  // Clicks here must not reach a clickable card around the menu (it would open its details).
  const keepInside = (event) => event.stopPropagation()

  const scopes = SCOPES.filter((scope) => scope !== 'merchant' || merchantKey(expense.note))

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        popoverTarget={popoverId}
        onClick={keepInside}
        aria-label={compact ? `Mark ${expense.note || expense.category.name} as expected` : undefined}
        title={compact ? 'Mark as expected' : undefined}
        className={
          compact
            ? 'inline-flex h-7 w-7 items-center justify-center rounded-md text-fg-subtle hover:bg-surface-2 hover:text-fg focus-visible:outline-2 focus-visible:outline-accent'
            : 'inline-flex items-center gap-1.5 rounded-md border border-line-strong px-2 py-1 text-xs text-fg-muted hover:bg-surface-2 hover:text-fg focus-visible:outline-2 focus-visible:outline-accent'
        }
      >
        <CalendarCheck size={compact ? 15 : 13} aria-hidden="true" />
        {!compact && 'Mark as expected'}
      </button>
      <div
        ref={popoverRef}
        id={popoverId}
        popover="auto"
        onClick={keepInside}
        role="dialog"
        aria-labelledby={labelId}
        className="fixed inset-auto m-0 rounded-xl border border-line-strong bg-surface p-3 text-left text-sm text-fg shadow-xl shadow-black/25"
      >
        <p id={labelId} className="font-medium text-fg">
          Mark as expected
        </p>
        <p className="mt-0.5 text-xs text-fg-subtle">It won’t show in Unusual expenses. Totals and the forecast still count it.</p>
        <form
          className="mt-3"
          onSubmit={(event) => {
            event.preventDefault()
            choose('this')
          }}
        >
          <label className="block text-xs text-fg-muted">
            Label <span className="text-fg-subtle">(optional)</span>
            <input
              ref={inputRef}
              value={label}
              maxLength={60}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="e.g. Annual insurance"
              className="mt-1 w-full rounded-md border border-line-strong bg-surface-2 px-2 py-1.5 text-sm text-fg placeholder:text-fg-subtle focus:border-accent focus:outline-none"
            />
          </label>
        </form>
        <div className="mt-3 grid gap-1" role="group" aria-label="Which expenses">
          {scopes.map((scope) => (
            <button
              key={scope}
              type="button"
              onClick={() => choose(scope)}
              className="truncate rounded-md px-2 py-1.5 text-left text-fg-muted hover:bg-surface-2 hover:text-fg focus-visible:bg-surface-2 focus-visible:text-fg focus-visible:outline-2 focus-visible:outline-accent"
            >
              {scopeText(scope, expense)}
            </button>
          ))}
        </div>
      </div>
    </>
  )
}

// The quiet "Expected · My rent" tag shown on expected expenses.
export function ExpectedTag({ expense }) {
  if (!expense.expected) return null
  const how = expense.expected_scope === 'merchant' ? 'for this merchant' : expense.expected_scope === 'category' ? `for ${expense.category.name}` : ''
  return (
    <span
      className="inline-flex max-w-full items-center gap-1 rounded-full border border-line px-2 py-0.5 text-[11px] text-fg-subtle"
      title={how ? `Always expected ${how}` : 'Marked as expected'}
    >
      <CalendarCheck size={11} aria-hidden="true" />
      <span className="truncate">{['Expected', expense.expected_label].filter(Boolean).join(' · ')}</span>
    </span>
  )
}
