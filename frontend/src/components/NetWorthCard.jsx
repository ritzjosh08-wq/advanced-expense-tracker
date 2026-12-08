import { formatPercent, formatSigned, tone } from '../utils/market'
import { formatMoney } from '../utils/format'
import ChartCard from './ChartCard'

// Total investment value from the portfolio, in the base currency.
export default function NetWorthCard({ portfolio, onOpen }) {
  if (!portfolio) return null
  const base = portfolio.base_currency
  const holdings = portfolio.holdings.length

  return (
    <ChartCard title="Net worth" subtitle="Investments" onExpand={onOpen}>
      {holdings === 0 ? (
        <p className="py-4 text-sm text-fg-subtle">No holdings yet. Add trades in Markets.</p>
      ) : (
        <div className="space-y-2">
          <p className="font-serif text-3xl text-fg tabular-nums">{formatMoney(portfolio.total_value, base)}</p>
          <p className={`text-sm tabular-nums ${tone(portfolio.day_change)}`}>
            {formatSigned(portfolio.day_change, base)} ({formatPercent(portfolio.day_change_percent)}) today
          </p>
          <p className="text-xs text-fg-subtle tabular-nums">
            {holdings} {holdings === 1 ? 'holding' : 'holdings'} · unrealised{' '}
            <span className={tone(portfolio.unrealised)}>{formatSigned(portfolio.unrealised, base)}</span>
          </p>
        </div>
      )}
    </ChartCard>
  )
}
