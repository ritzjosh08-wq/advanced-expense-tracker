import { withLive } from '../../hooks/useLivePrices'
import { formatPercent, formatPrice, formatSigned, tone } from '../../utils/market'
import Flash from './Flash'
import Sparkline from './Sparkline'

export default function Watchlist({ items, prices = {}, sparklines, onPick, onRemove }) {
  if (!items) return <p className="py-8 text-center text-sm text-fg-subtle">Loading…</p>
  if (items.length === 0)
    return <p className="py-8 text-center text-sm text-fg-subtle">Your watchlist is empty. Search for a stock to add it.</p>

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-fg-subtle">
            <th className="py-2 pr-3 font-normal">Symbol</th>
            <th className="py-2 pr-3 text-right font-normal">Last</th>
            <th className="py-2 pr-3 text-right font-normal">Change</th>
            <th className="py-2 pr-3 text-right font-normal">%</th>
            {sparklines && <th className="hidden py-2 pr-3 font-normal sm:table-cell">1M</th>}
            <th className="py-2 font-normal">
              <span className="sr-only">Remove</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const q = withLive(item.quote, prices[item.symbol])
            return (
              <tr key={item.symbol} className="border-t border-line">
                <td className="py-2 pr-3">
                  <button
                    type="button"
                    onClick={() => onPick({ symbol: item.symbol, name: item.name })}
                    className="text-left hover:text-accent"
                  >
                    <span className="block font-medium text-fg">{item.symbol}</span>
                    <span className="block max-w-[12rem] truncate text-xs text-fg-subtle">{q?.name ?? item.name}</span>
                  </button>
                </td>
                <td className="py-2 pr-3 text-right text-fg tabular-nums">
                  <Flash value={q?.price} className="px-1">
                    {q ? formatPrice(q.price, q.currency) : '—'}
                  </Flash>
                  {q?.stale && !q.live && <span className="ml-1 text-xs text-fg-subtle" title="Delayed">*</span>}
                </td>
                <td className={`py-2 pr-3 text-right tabular-nums ${tone(q?.change)}`}>
                  {q ? formatSigned(q.change, q.currency) : '—'}
                </td>
                <td className={`py-2 pr-3 text-right tabular-nums ${tone(q?.percent_change)}`}>
                  {q ? formatPercent(q.percent_change) : '—'}
                </td>
                {sparklines && (
                  <td className="hidden py-2 pr-3 sm:table-cell">
                    <Sparkline points={sparklines[item.symbol]} label={`${item.symbol}, last month`} />
                  </td>
                )}
                <td className="py-2 text-right">
                  <button
                    type="button"
                    onClick={() => onRemove(item.symbol)}
                    aria-label={`Remove ${item.symbol}`}
                    className="rounded-md px-2 py-1 text-fg-subtle hover:bg-surface-2 hover:text-negative"
                  >
                    ✕
                  </button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
