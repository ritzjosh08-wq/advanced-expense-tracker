import { animate, motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { MAX_CARDS, REVEAL_TIMING } from '../config/importReveal'
import { CategoryIcon } from './CategoryBadge'
import { colorFor } from '../utils/colors'
import { formatMoney } from '../utils/format'
import { useReducedMotion } from '../utils/useReducedMotion'

// Up to MAX_CARDS cards; any further categories are folded into a last "N more" card.
function buildCards(summary) {
  if (summary.length <= MAX_CARDS) return summary
  const shown = summary.slice(0, MAX_CARDS - 1)
  const rest = summary.slice(MAX_CARDS - 1)
  return [
    ...shown,
    {
      category: `${rest.length} more categories`,
      count: rest.reduce((sum, c) => sum + c.count, 0),
      total: rest.reduce((sum, c) => sum + Number(c.total), 0),
      folded: true,
    },
  ]
}

function percent(share) {
  if (share > 0 && share < 0.01) return '<1%'
  return `${Math.round(share * 100)}%`
}

// The summary after an import: the total counts up and the category cards fade in, each
// with its total, number of expenses and share of the import. Esc (or Skip) jumps to the
// end; Esc again closes. With reduced motion it opens already finished, with no movement.
export default function ImportReveal({ result, colors, onClose }) {
  const reducedMotion = useReducedMotion()
  const cards = buildCards(result.summary)
  const grandTotal = Number(result.total)

  const dialogRef = useRef(null)
  const timers = useRef([])
  const [shownTotal, setShownTotal] = useState(reducedMotion ? grandTotal : 0)
  const [visibleCards, setVisibleCards] = useState(reducedMotion ? cards.length : 0)
  const [finished, setFinished] = useState(reducedMotion)

  const finish = useCallback(() => {
    timers.current.forEach(clearTimeout)
    timers.current = []
    setShownTotal(grandTotal)
    setVisibleCards(cards.length)
    setFinished(true)
  }, [grandTotal, cards.length])

  // Open as a modal dialog: the browser traps focus and puts it above everything.
  useEffect(() => {
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  // The sequence: the total counts up while the cards fade in one after another.
  useEffect(() => {
    if (reducedMotion) return
    const counting = animate(0, grandTotal, {
      duration: REVEAL_TIMING.countUp,
      ease: [0.2, 0.7, 0.2, 1],
      onUpdate: setShownTotal,
    })
    const at = (seconds, action) => timers.current.push(setTimeout(action, seconds * 1000))
    cards.forEach((_, index) => {
      at(REVEAL_TIMING.firstCard + index * REVEAL_TIMING.betweenCards, () => setVisibleCards(index + 1))
    })
    at(Math.max(REVEAL_TIMING.countUp, REVEAL_TIMING.firstCard + cards.length * REVEAL_TIMING.betweenCards), () =>
      setFinished(true),
    )
    return () => {
      counting.stop()
      timers.current.forEach(clearTimeout)
      timers.current = []
    }
    // Runs once per summary; the result does not change while it is open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleCancel(event) {
    // Esc: the first press skips the animation, the next one closes.
    event.preventDefault()
    if (finished) onClose()
    else finish()
  }

  const categoryCount = result.summary.length

  return (
    <dialog
      ref={dialogRef}
      onCancel={handleCancel}
      aria-labelledby="reveal-title"
      aria-describedby="reveal-summary"
      className="m-auto max-h-[92vh] w-[min(46rem,94vw)] overflow-hidden rounded-2xl border border-line-strong bg-surface p-0 text-fg shadow-2xl shadow-black/30 backdrop:bg-black/60 backdrop:backdrop-blur-sm"
    >
      <div className="flex max-h-[92vh] flex-col overflow-y-auto px-6 py-7 sm:px-9">
        <p id="reveal-title" className="text-sm text-fg-subtle">
          Import complete
        </p>
        <p className="mt-1 font-serif text-5xl text-fg tabular-nums sm:text-6xl" aria-hidden="true">
          {formatMoney(shownTotal)}
        </p>
        <p id="reveal-summary" className="mt-2 text-fg-muted">
          <span className="sr-only">{formatMoney(grandTotal)} in </span>
          {result.imported} {result.imported === 1 ? 'expense' : 'expenses'} across {categoryCount}{' '}
          {categoryCount === 1 ? 'category' : 'categories'}
          {result.skipped.length > 0 &&
            `; ${result.skipped.length} ${result.skipped.length === 1 ? 'row' : 'rows'} skipped`}
          .
        </p>

        <ul className="mt-6 grid gap-3 sm:grid-cols-2" aria-label="Imported by category">
          {cards.slice(0, visibleCards).map((card) => {
            const color = card.folded ? undefined : colorFor(colors, card.category)
            const share = grandTotal > 0 ? Number(card.total) / grandTotal : 0
            return (
              <motion.li
                key={card.category}
                initial={reducedMotion ? false : { opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, ease: 'easeOut' }}
                className="rounded-xl border border-line bg-surface-2/60 p-4"
              >
                <div className="flex items-center gap-3">
                  <CategoryIcon name={card.folded ? 'Other' : card.category} size="md" color={color} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="truncate font-medium text-fg">{card.category}</span>
                      <span className="text-base font-medium text-fg tabular-nums">{formatMoney(card.total)}</span>
                    </div>
                    <p className="flex justify-between gap-2 text-xs text-fg-subtle tabular-nums">
                      <span>
                        {card.count} {card.count === 1 ? 'expense' : 'expenses'}
                      </span>
                      <span>{percent(share)} of total</span>
                    </p>
                  </div>
                </div>
                <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-3" aria-hidden="true">
                  <motion.div
                    initial={reducedMotion ? false : { width: 0 }}
                    animate={{ width: `${Math.max(share * 100, 1.5)}%` }}
                    transition={{ duration: 0.5, ease: 'easeOut' }}
                    className="h-full rounded-full"
                    style={{ backgroundColor: color ?? 'var(--series-other)' }}
                  />
                </div>
              </motion.li>
            )
          })}
        </ul>

        <div className="mt-7 flex justify-end">
          {finished ? (
            <button
              type="button"
              onClick={onClose}
              autoFocus
              className="rounded-lg bg-accent px-5 py-2 font-medium text-accent-ink hover:bg-accent-strong"
            >
              See my expenses
            </button>
          ) : (
            <button
              type="button"
              onClick={finish}
              autoFocus
              className="rounded-lg border border-line-strong px-4 py-2 text-sm text-fg-muted hover:bg-surface-2 hover:text-fg"
            >
              Skip <span className="text-fg-subtle">(Esc)</span>
            </button>
          )}
        </div>
      </div>
    </dialog>
  )
}
