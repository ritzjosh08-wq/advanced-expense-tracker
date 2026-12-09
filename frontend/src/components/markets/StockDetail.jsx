import { useEffect, useState } from 'react'
import { exchangeTime, withLive } from '../../hooks/useLivePrices'
import {
  formatCompact,
  formatPercent,
  formatPrice,
  formatSigned,
  RANGES,
  tone,
  updatedLabel,
} from '../../utils/market'
import Flash from './Flash'
import LiveBadge from './LiveBadge'
import PriceChart from './PriceChart'

function Stat({ label, children }) {
  return (
    <div>
      <dt className="text-xs text-fg-subtle">{label}</dt>
      <dd className="text-sm text-fg tabular-nums">{children}</dd>
    </div>
  )
}

export default function StockDetail({ symbol, name, onQuote, onHistory, watched, onWatch, onTrade, onClose, live, charts = true }) {
  const [fetched, setQuote] = useState(null)
  const tick = live?.prices?.[symbol]
  const quote = fetched && withLive(fetched, tick)
  // Live trades, as points to append to the 1D chart (New York time, like Twelve Data's).
  const [ticks, setTicks] = useState([])
  const [lastTick, setLastTick] = useState(null)
  if (tick && tick.time !== lastTick) {
    setLastTick(tick.time)
    setTicks([...ticks.slice(-499), { time: exchangeTime(tick.time), close: tick.price }])
  }
  const [range, setRange] = useState('1M')
  const [chart, setChart] = useState(null) // { range, history } or { range, error }
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    onQuote(symbol)
      .then((q) => !cancelled && setQuote(q))
      .catch((err) => !cancelled && setError(err.message))
    return () => {
      cancelled = true
    }
  }, [symbol, onQuote])

  useEffect(() => {
    if (!charts) return undefined
    let cancelled = false
    onHistory(symbol, range)
      .then((history) => !cancelled && setChart({ range, history }))
      .catch((err) => !cancelled && setChart({ range, error: err.message }))
    return () => {
      cancelled = true
    }
  }, [symbol, range, attempt, onHistory, charts])

  async function watch() {
    setBusy(true)
    try {
      await onWatch(symbol, quote?.name ?? name)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const currency = quote?.currency
  const points = chart?.history?.points ?? []
  const lastTime = points.at(-1)?.time
  const chartPoints =
    range === '1D' && lastTime
      ? [...points, ...ticks.filter((t) => t.time > lastTime && t.time.slice(0, 10) === lastTime.slice(0, 10))]
      : points

  return (
    <section className="panel rounded-2xl p-5" aria-label={`${symbol} details`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-fg">
            {symbol}
            <span className="ml-2 text-sm font-normal text-fg-subtle">{quote?.name ?? name}</span>
          </h2>
          {quote && (
            <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
              <Flash value={quote.price} className="px-1 font-serif text-3xl text-fg tabular-nums">
                {formatPrice(quote.price, currency)}
              </Flash>
              <span className={`text-sm tabular-nums ${tone(quote.change)}`}>
                {formatSigned(quote.change, currency)} ({formatPercent(quote.percent_change)})
              </span>
            </p>
          )}
          {quote && (
            <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-fg-subtle">
              {tick && live ? (
                <LiveBadge live={live} />
              ) : (
                <>
                  {quote.is_market_open ? 'Market open' : 'Market closed'} · {updatedLabel(quote.updated_at)}
                  {quote.stale && ' (delayed)'}
                </>
              )}
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={() => onTrade(symbol, quote)} className="btn-secondary text-sm">
            Add trade
          </button>
          <button type="button" onClick={watch} disabled={watched || busy} className="btn-primary text-sm">
            {watched ? 'On watchlist' : 'Add to watchlist'}
          </button>
          <button type="button" onClick={onClose} aria-label="Close" className="btn-secondary px-3 text-sm">
            ✕
          </button>
        </div>
      </div>

      {error && <p className="notice-negative mt-4">{error}</p>}

      {charts && (
        <>
          <div className="mt-4 flex gap-1" role="group" aria-label="Chart range">
            {RANGES.map((r) => (
              <button
                key={r}
                type="button"
                aria-pressed={range === r}
                onClick={() => setRange(r)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium tabular-nums ${
                  range === r ? 'bg-surface-3 text-fg' : 'text-fg-subtle hover:text-fg'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
          <div className="mt-2">
            {chart?.range !== range ? (
              <p className="py-16 text-center text-sm text-fg-subtle">Loading…</p>
            ) : chart.error ? (
              <div className="py-14 text-center text-sm text-fg-subtle">
                <p>{chart.error}</p>
                <button type="button" onClick={() => setAttempt((n) => n + 1)} className="btn-secondary mt-3 text-sm">
                  Try again
                </button>
              </div>
            ) : chartPoints.length > 1 ? (
              <PriceChart points={chartPoints} range={range} currency={currency} streaming={chartPoints !== points} />
            ) : (
              <p className="py-16 text-center text-sm text-fg-subtle">No data</p>
            )}
          </div>
        </>
      )}

      {quote && (
        <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-line pt-4 sm:grid-cols-4">
          <Stat label="Open">{formatPrice(quote.open, currency)}</Stat>
          <Stat label="Day range">
            {formatPrice(quote.low, currency)} – {formatPrice(quote.high, currency)}
          </Stat>
          <Stat label="Previous close">{formatPrice(quote.previous_close, currency)}</Stat>
          <Stat label="Volume">{formatCompact(quote.volume)}</Stat>
          <Stat label="Market cap">{quote.market_cap ? formatCompact(quote.market_cap) : '—'}</Stat>
          <Stat label="Exchange">{quote.exchange ?? '—'}</Stat>
          <Stat label="Currency">{currency}</Stat>
        </dl>
      )}
    </section>
  )
}
