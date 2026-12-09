import { liveState } from '../../hooks/useLivePrices'

const LABELS = {
  live: { text: 'Live', title: 'US prices update in real time' },
  delayed: { text: 'Delayed', title: 'Prices may be up to a few minutes old' },
  closed: { text: 'Market closed', title: 'US market is closed: prices are the last close' },
}

// A small status pill: Live (pulsing dot), Delayed, or Market closed.
export default function LiveBadge({ live, className = '' }) {
  const state = liveState(live)
  const { text, title } = LABELS[state]
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium live-badge-${state} ${className}`}
    >
      <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full live-dot-${state}`} />
      {text}
    </span>
  )
}
