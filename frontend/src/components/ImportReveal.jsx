import confetti from 'canvas-confetti'
import { animate, motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { categoryTheme } from '../config/categories'
import { MAX_CARDS, REVEAL_TIMING } from '../config/importReveal'
import { CategoryIcon } from './CategoryBadge'
import { colorFor } from '../utils/colors'
import { formatMoney } from '../utils/format'
import { useReducedMotion } from '../utils/useReducedMotion'

// Copper and gold flecks (canvas-confetti needs real colours, not CSS variables).
// Confetti takes the current theme's colours (canvas-confetti needs real hex values).
function confettiColors() {
  const style = getComputedStyle(document.documentElement)
  return ['--accent', '--accent-strong', '--series-1', '--fg'].map((v) => style.getPropertyValue(v).trim())
}

const SOUND_KEY = 'expense-tracker-reveal-sound'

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

// A short, quiet tone that rises with each card. Only plays when the user turned sound on.
function playTone(audio, step) {
  const oscillator = audio.createOscillator()
  const gain = audio.createGain()
  oscillator.type = 'sine'
  oscillator.frequency.value = 523.25 * 2 ** (step / 12)
  gain.gain.setValueAtTime(0.0001, audio.currentTime)
  gain.gain.exponentialRampToValueAtTime(0.08, audio.currentTime + 0.01)
  gain.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + 0.18)
  oscillator.connect(gain).connect(audio.destination)
  oscillator.start()
  oscillator.stop(audio.currentTime + 0.2)
}

// The "results reveal" after an import: the total counts up, then one card per category
// lands in turn, then confetti. Esc (or Skip) jumps to the end; Esc again closes.
// With reduced motion it opens already finished: no movement, no confetti.
export default function ImportReveal({ result, colors, onClose }) {
  const reducedMotion = useReducedMotion()
  const cards = buildCards(result.summary)
  const grandTotal = Number(result.total)

  const dialogRef = useRef(null)
  const canvasRef = useRef(null)
  const audioRef = useRef(null)
  const timers = useRef([])
  const [shownTotal, setShownTotal] = useState(reducedMotion ? grandTotal : 0)
  const [visibleCards, setVisibleCards] = useState(reducedMotion ? cards.length : 0)
  const [finished, setFinished] = useState(reducedMotion)
  const [sound, setSound] = useState(() => localStorage.getItem(SOUND_KEY) === 'on')
  const soundRef = useRef(sound)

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

  // The sequence: count up, cards one by one, then confetti.
  useEffect(() => {
    if (reducedMotion) return
    const counting = animate(0, grandTotal, {
      duration: REVEAL_TIMING.countUp,
      ease: [0.2, 0.7, 0.2, 1],
      onUpdate: setShownTotal,
    })
    const at = (seconds, action) => timers.current.push(setTimeout(action, seconds * 1000))
    cards.forEach((_, index) => {
      at(REVEAL_TIMING.firstCard + index * REVEAL_TIMING.betweenCards, () => {
        setVisibleCards(index + 1)
        if (soundRef.current && audioRef.current) playTone(audioRef.current, index * 2)
      })
    })
    const end = REVEAL_TIMING.firstCard + cards.length * REVEAL_TIMING.betweenCards
    at(end + REVEAL_TIMING.confettiAfterLastCard, () => {
      setFinished(true)
      const burst = confetti.create(canvasRef.current, { resize: true })
      burst({ particleCount: 60, spread: 70, origin: { y: 0.35 }, colors: confettiColors(), scalar: 0.8 })
    })
    return () => {
      counting.stop()
      timers.current.forEach(clearTimeout)
      timers.current = []
    }
    // Runs once per reveal; the result does not change while it is open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleCancel(event) {
    // Esc: the first press skips the animation, the next one closes.
    event.preventDefault()
    if (finished) onClose()
    else finish()
  }

  function toggleSound() {
    const next = !sound
    setSound(next)
    soundRef.current = next
    localStorage.setItem(SOUND_KEY, next ? 'on' : 'off')
    if (next && !audioRef.current) audioRef.current = new AudioContext()
  }

  const categoryCount = result.summary.length

  return (
    <dialog
      ref={dialogRef}
      onCancel={handleCancel}
      aria-labelledby="reveal-title"
      aria-describedby="reveal-summary"
      className="m-auto max-h-[92vh] w-[min(46rem,94vw)] overflow-hidden rounded-2xl border border-line-strong bg-surface p-0 text-fg shadow-2xl shadow-black/30 backdrop:bg-black/60 backdrop:backdrop-blur-md"
    >
      <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none absolute inset-0 z-10 h-full w-full" />
      <div className="relative flex max-h-[92vh] flex-col overflow-y-auto px-6 py-7 sm:px-9">
        <p id="reveal-title" className="text-sm text-fg-subtle">
          Statement imported
        </p>
        <p className="mt-1 font-serif text-5xl text-accent tabular-nums sm:text-6xl" aria-hidden="true">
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

        <ul className="mt-6 grid gap-3 sm:grid-cols-2">
          {cards.slice(0, visibleCards).map((card, index) => {
            const theme = categoryTheme(card.folded ? 'Other' : card.category)
            const color = card.folded ? undefined : colorFor(colors, card.category)
            const share = grandTotal > 0 ? Number(card.total) / grandTotal : 0
            return (
              <motion.li
                key={card.category}
                initial={reducedMotion ? false : { opacity: 0, y: 18, scale: 0.92, rotate: index % 2 ? 1.5 : -1.5 }}
                animate={{ opacity: 1, y: 0, scale: 1, rotate: 0 }}
                transition={{ type: 'spring', stiffness: 320, damping: 22 }}
                className="rounded-xl border border-line bg-surface-2/60 p-4"
                style={color ? { borderColor: `color-mix(in srgb, ${color} 40%, transparent)` } : undefined}
              >
                <div className="flex items-start gap-3">
                  <CategoryIcon name={card.folded ? 'Other' : card.category} size="lg" color={color} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="truncate font-medium text-fg">{card.category}</span>
                      <span className="font-serif text-lg text-fg tabular-nums">{formatMoney(card.total)}</span>
                    </div>
                    <p className="text-xs text-fg-subtle">
                      <span aria-hidden="true">{theme.emoji.join('')} </span>
                      {card.folded ? 'Smaller categories' : theme.line}, {card.count}{' '}
                      {card.count === 1 ? 'expense' : 'expenses'}
                    </p>
                  </div>
                </div>
                <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-2" aria-hidden="true">
                  <motion.div
                    initial={reducedMotion ? false : { width: 0 }}
                    animate={{ width: `${Math.max(share * 100, 2)}%` }}
                    transition={{ duration: 0.6, delay: 0.1, ease: 'easeOut' }}
                    className="h-full rounded-full"
                    style={{ backgroundColor: color ?? 'var(--series-other)' }}
                  />
                </div>
              </motion.li>
            )
          })}
        </ul>

        <div className="mt-7 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={toggleSound}
            aria-pressed={sound}
            className="rounded-lg px-2 py-1 text-sm text-fg-subtle hover:text-fg"
          >
            Sound: {sound ? 'on' : 'off'}
          </button>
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
