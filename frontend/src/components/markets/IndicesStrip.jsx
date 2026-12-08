import { formatPercent, formatPrice, tone } from '../../utils/market'

// Each index is shown through the ETF that tracks it; the ETF is named under the price.
export default function IndicesStrip({ indices, onPick }) {
  if (!indices) return <div className="h-[88px]" aria-hidden="true" />
  return (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Indices">
      {indices.map((index) => {
        const q = index.quote
        return (
          <li key={index.name}>
            <button
              type="button"
              onClick={() => onPick({ symbol: index.symbol, name: `${index.symbol} (tracks ${index.tracks})` })}
              title={`Shown through ${index.symbol}, an ETF tracking the ${index.tracks}`}
              className="panel glow-hover w-full rounded-xl px-3 py-2.5 text-left"
            >
              <span className="block truncate text-xs text-fg-subtle">{index.name}</span>
              <span className="flex items-baseline justify-between gap-2">
                <span className="text-sm font-medium text-fg tabular-nums">
                  {q ? formatPrice(q.price, q.currency) : '—'}
                </span>
                <span className={`text-xs tabular-nums ${q ? tone(q.percent_change) : 'text-fg-subtle'}`}>
                  {q ? formatPercent(q.percent_change) : ''}
                </span>
              </span>
              <span className="block text-[11px] text-fg-subtle">via {index.symbol}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
