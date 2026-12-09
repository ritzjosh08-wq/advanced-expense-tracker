import { useState } from 'react'
import { OTHER_COLOR, SERIES_COLORS } from '../../utils/colors'
import { formatDate } from '../../utils/format'
import { formatPercent, formatPrice, formatQuantity, formatSigned, tone } from '../../utils/market'
import { Donut, Swatch } from '../CategoryPieChart'
import Flash from './Flash'

function Tile({ label, value, change, percent, currency }) {
  return (
    <div className="panel rounded-xl px-4 py-3">
      <p className="text-xs text-fg-subtle">{label}</p>
      {value !== undefined ? (
        <p className="font-serif text-2xl text-fg tabular-nums">
          <Flash value={value}>{formatPrice(value, currency)}</Flash>
        </p>
      ) : (
        <p className={`font-serif text-2xl tabular-nums ${tone(change)}`}>{formatSigned(change, currency)}</p>
      )}
      {percent !== undefined && <p className={`text-xs tabular-nums ${tone(percent)}`}>{formatPercent(percent)}</p>}
    </div>
  )
}

// Top holdings keep their own colour (by symbol order of value); the rest fold into "Other".
function slices(holdings) {
  const top = holdings.slice(0, SERIES_COLORS.length - 1)
  const rest = holdings.slice(SERIES_COLORS.length - 1)
  const rows = top.map((h, i) => ({ category: h.symbol, total: Number(h.market_value_base), color: SERIES_COLORS[i] }))
  if (rest.length) {
    rows.push({ category: `Other (${rest.length})`, total: rest.reduce((s, h) => s + Number(h.market_value_base), 0), color: OTHER_COLOR })
  }
  const total = rows.reduce((s, r) => s + r.total, 0)
  return rows.map((r) => ({ ...r, share: total ? (r.total / total) * 100 : 0 }))
}

export default function Portfolio({ portfolio, trades, onPick, onDeleteTrade }) {
  const [active, setActive] = useState(null)
  if (!portfolio) return <p className="py-8 text-center text-sm text-fg-subtle">Loading…</p>
  const base = portfolio.base_currency
  const holdings = portfolio.holdings
  const allocation = slices(holdings)

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile label="Total value" value={portfolio.total_value} currency={base} />
        <Tile label="Today" change={portfolio.day_change} percent={portfolio.day_change_percent} currency={base} />
        <Tile label="Unrealised P/L" change={portfolio.unrealised} percent={portfolio.unrealised_percent} currency={base} />
        <Tile label="Realised P/L" change={portfolio.realised} currency={base} />
      </div>

      {holdings.length === 0 ? (
        <p className="py-6 text-center text-sm text-fg-subtle">No holdings. Add a buy to start.</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[1fr_14rem]">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Holdings</caption>
              <thead>
                <tr className="text-left text-xs text-fg-subtle">
                  <th className="py-2 pr-3 font-normal">Holding</th>
                  <th className="py-2 pr-3 text-right font-normal">Qty</th>
                  <th className="py-2 pr-3 text-right font-normal">Avg cost</th>
                  <th className="py-2 pr-3 text-right font-normal">Price</th>
                  <th className="py-2 pr-3 text-right font-normal">Value</th>
                  <th className="py-2 pr-3 text-right font-normal">P/L</th>
                  <th className="py-2 text-right font-normal">Weight</th>
                </tr>
              </thead>
              <tbody>
                {holdings.map((h, index) => (
                  <tr
                    key={h.symbol}
                    onMouseEnter={() => setActive(Math.min(index, allocation.length - 1))}
                    onMouseLeave={() => setActive(null)}
                    className="border-t border-line"
                  >
                    <td className="py-2 pr-3">
                      <button type="button" onClick={() => onPick({ symbol: h.symbol, name: h.name })} className="flex items-center gap-2 text-left hover:text-accent">
                        <Swatch color={allocation[Math.min(index, allocation.length - 1)].color} />
                        <span>
                          <span className="block font-medium text-fg">{h.symbol}</span>
                          <span className="block max-w-[10rem] truncate text-xs text-fg-subtle">{h.name}</span>
                        </span>
                      </button>
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatQuantity(h.quantity)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatPrice(h.average_cost, h.currency)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">
                      <Flash value={h.price} className="px-1">
                        {formatPrice(h.price, h.currency)}
                      </Flash>
                      {(!h.price_from_quote || h.stale) && (
                        <span className="ml-1 text-xs text-fg-subtle" title={h.price_from_quote ? 'Delayed' : 'Last trade price'}>
                          *
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-3 text-right text-fg tabular-nums">
                      <Flash value={h.market_value} className="px-1">
                        {formatPrice(h.market_value, h.currency)}
                      </Flash>
                    </td>
                    <td className={`py-2 pr-3 text-right tabular-nums ${tone(h.unrealised)}`}>
                      {formatSigned(h.unrealised, h.currency)}
                      <span className="block text-xs">{formatPercent(h.unrealised_percent)}</span>
                    </td>
                    <td className="py-2 text-right tabular-nums text-fg-muted">{Number(h.allocation).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-fg-subtle">* Delayed, or the last trade price when no quote is available.</p>
          </div>
          <div className="flex flex-col items-center gap-3">
            <Donut slices={allocation} active={active} onActive={setActive} label="Allocation by holding" total={Number(portfolio.total_value)} className="w-48" />
          </div>
        </div>
      )}

      <section>
        <h3 className="mb-2 text-sm font-semibold text-fg">Trade history</h3>
        {trades.length === 0 ? (
          <p className="text-sm text-fg-subtle">No trades yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-fg-subtle">
                  <th className="py-2 pr-3 font-normal">Date</th>
                  <th className="py-2 pr-3 font-normal">Trade</th>
                  <th className="py-2 pr-3 text-right font-normal">Qty</th>
                  <th className="py-2 pr-3 text-right font-normal">Price</th>
                  <th className="py-2 pr-3 text-right font-normal">Fees</th>
                  <th className="py-2 font-normal">
                    <span className="sr-only">Delete</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t) => (
                  <tr key={t.id} className="border-t border-line">
                    <td className="py-2 pr-3 whitespace-nowrap text-fg-muted">{formatDate(t.trade_date)}</td>
                    <td className="py-2 pr-3">
                      <span className={t.side === 'buy' ? 'text-positive' : 'text-negative'}>{t.side === 'buy' ? 'Buy' : 'Sell'}</span>{' '}
                      <span className="font-medium text-fg">{t.symbol}</span>
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatQuantity(t.quantity)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatPrice(t.price, t.currency)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums text-fg-subtle">{formatPrice(t.fees, t.currency)}</td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => onDeleteTrade(t)}
                        aria-label={`Delete ${t.side} of ${t.symbol} on ${t.trade_date}`}
                        className="rounded-md px-2 py-1 text-fg-subtle hover:bg-surface-2 hover:text-negative"
                      >
                        ✕
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
