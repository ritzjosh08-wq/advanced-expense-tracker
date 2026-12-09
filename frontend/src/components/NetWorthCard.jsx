import { useEffect, useMemo, useRef, useState } from 'react'
import { useAuth } from '../auth'
import { portfolioWithLive, useLivePrices } from '../hooks/useLivePrices'
import { formatPercent, formatSigned, tone } from '../utils/market'
import { formatMoney } from '../utils/format'
import ChartCard from './ChartCard'
import Flash from './markets/Flash'
import LiveBadge from './markets/LiveBadge'

// Whether the element is on screen (the live socket only runs while the card is visible).
function useInView() {
  const ref = useRef(null)
  const [inView, setInView] = useState(false)
  useEffect(() => {
    const element = ref.current
    if (!element || typeof IntersectionObserver === 'undefined') return undefined
    const observer = new IntersectionObserver(([entry]) => setInView(entry.isIntersecting))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  return [ref, inView]
}

// Total investment value from the portfolio, in the base currency, revalued at live US prices.
export default function NetWorthCard({ portfolio: fetched, onOpen }) {
  const { token } = useAuth() ?? {}
  const [ref, inView] = useInView()
  const symbols = useMemo(() => (fetched?.holdings ?? []).map((h) => h.symbol), [fetched])
  const live = useLivePrices(token, symbols, inView)
  const portfolio = useMemo(() => portfolioWithLive(fetched, live.prices), [fetched, live.prices])

  if (!portfolio) return null
  const base = portfolio.base_currency
  const holdings = portfolio.holdings.length

  return (
    <ChartCard title="Net worth" subtitle="Investments" onExpand={onOpen}>
      <div ref={ref}>
        {holdings === 0 ? (
          <p className="py-4 text-sm text-fg-subtle">No holdings yet. Add trades in Markets.</p>
        ) : (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-serif text-3xl text-fg tabular-nums">
                <Flash value={portfolio.total_value} className="px-1">
                  {formatMoney(portfolio.total_value, base)}
                </Flash>
              </p>
              {symbols.length > 0 && live.status && <LiveBadge live={live} />}
            </div>
            <p className={`text-sm tabular-nums ${tone(portfolio.day_change)}`}>
              {formatSigned(portfolio.day_change, base)} ({formatPercent(portfolio.day_change_percent)}) today
            </p>
            <p className="text-xs text-fg-subtle tabular-nums">
              {holdings} {holdings === 1 ? 'holding' : 'holdings'} · unrealised{' '}
              <span className={tone(portfolio.unrealised)}>{formatSigned(portfolio.unrealised, base)}</span>
            </p>
          </div>
        )}
      </div>
    </ChartCard>
  )
}
