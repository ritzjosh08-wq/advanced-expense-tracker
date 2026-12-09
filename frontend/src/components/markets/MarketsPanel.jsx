import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../../api'
import Modal from '../Modal'
import { portfolioWithLive, useLivePrices } from '../../hooks/useLivePrices'
import IndicesStrip from './IndicesStrip'
import LiveBadge from './LiveBadge'
import Portfolio from './Portfolio'
import StockDetail from './StockDetail'
import SymbolSearch from './SymbolSearch'
import TradeForm from './TradeForm'
import Watchlist from './Watchlist'
import { tradeDraft, usePolling } from '../../utils/market'

const VIEWS = [
  { id: 'watchlist', label: 'Watchlist' },
  { id: 'portfolio', label: 'Portfolio' },
]

export default function MarketsPanel({ token, onPortfolioChange }) {
  const [status, setStatus] = useState(null)
  const [view, setView] = useState('watchlist')
  const [indices, setIndices] = useState(null)
  const [watchlist, setWatchlist] = useState(null)
  const [sparklines, setSparklines] = useState({})
  const [portfolio, setPortfolio] = useState(null)
  const [trades, setTrades] = useState([])
  const [selected, setSelected] = useState(null)
  const [tradeForm, setTradeForm] = useState(null)
  const [error, setError] = useState('')
  const requested = useRef(new Set())

  const enabled = status?.enabled
  // Watchlist prices come from Twelve Data, or from the live US stream when only that is on.
  const pricesOn = Boolean(enabled || status?.live)
  // Price history (charts, sparklines): not on every provider (Finnhub's free plan has none).
  const charts = Boolean(enabled && status?.charts !== false)

  // Real-time US prices for everything on screen here (only while this panel is open).
  const streamed = useMemo(
    () => [...(watchlist ?? []).map((i) => i.symbol), ...(portfolio?.holdings ?? []).map((h) => h.symbol)],
    [watchlist, portfolio],
  )
  const live = useLivePrices(token, streamed, pricesOn)
  const livePortfolio = useMemo(() => portfolioWithLive(portfolio, live.prices), [portfolio, live.prices])

  useEffect(() => {
    api
      .marketStatus(token)
      .then(setStatus)
      .catch(() => setStatus({ enabled: false }))
  }, [token])

  const loadLive = useCallback(() => {
    if (enabled) api.marketIndices(token).then(setIndices).catch(() => {})
    if (pricesOn) api.watchlist(token).then(setWatchlist).catch((err) => setError(err.message))
  }, [token, enabled, pricesOn])

  const loadPortfolio = useCallback(() => {
    Promise.all([api.portfolio(token), api.trades(token)])
      .then(([p, t]) => {
        setPortfolio(p)
        setTrades(t)
      })
      .catch((err) => setError(err.message))
  }, [token])

  useEffect(() => {
    if (status === null) return
    loadLive()
    loadPortfolio()
  }, [status, enabled, loadLive, loadPortfolio])

  usePolling(() => {
    loadLive()
    if (view === 'portfolio') loadPortfolio()
  })

  // Sparklines: one month of daily closes per symbol, fetched once (the server caches them).
  useEffect(() => {
    if (!watchlist || !charts) return
    for (const item of watchlist) {
      if (requested.current.has(item.symbol)) continue
      requested.current.add(item.symbol)
      api
        .marketHistory(token, item.symbol, '1M', true)
        .then((h) => setSparklines((s) => ({ ...s, [item.symbol]: h.points })))
        .catch(() => requested.current.delete(item.symbol)) // try again on the next poll
    }
  }, [watchlist, token, charts])

  const onSearch = useCallback((q) => api.marketSearch(token, q), [token])
  const onQuote = useCallback((symbol) => api.marketQuote(token, symbol), [token])
  const onHistory = useCallback((symbol, range) => api.marketHistory(token, symbol, range), [token])

  async function watch(symbol, name) {
    await api.watch(token, symbol, name)
    setWatchlist(await api.watchlist(token))
  }

  async function unwatch(symbol) {
    try {
      await api.unwatch(token, symbol)
      setWatchlist((items) => items.filter((i) => i.symbol !== symbol))
    } catch (err) {
      setError(err.message)
    }
  }

  async function saveTrade(trade) {
    await api.addTrade(token, trade)
    setTradeForm(null)
    setView('portfolio')
    loadPortfolio()
    onPortfolioChange?.()
  }

  async function deleteTrade(trade) {
    if (!window.confirm(`Delete this ${trade.side} of ${trade.symbol}?`)) return
    try {
      await api.deleteTrade(token, trade.id)
      loadPortfolio()
      onPortfolioChange?.()
    } catch (err) {
      setError(err.message)
    }
  }

  if (status === null) return null

  return (
    <div className="space-y-6">
      {enabled ? (
        <>
          <IndicesStrip indices={indices} onPick={setSelected} />
          <SymbolSearch onSearch={onSearch} onPick={setSelected} />
        </>
      ) : (
        <p className="panel rounded-xl px-4 py-3 text-sm text-fg-muted">
          {status?.live
            ? 'Search and charts aren’t available on this site, but US stock prices still update live.'
            : 'Live prices aren’t available on this site. Trades and holdings still work, valued at your last trade price.'}
        </p>
      )}

      {error && (
        <p role="alert" className="notice-negative">
          {error}
        </p>
      )}

      {selected && enabled && (
        <StockDetail
          key={selected.symbol}
          symbol={selected.symbol}
          name={selected.name}
          onQuote={onQuote}
          onHistory={onHistory}
          watched={watchlist?.some((i) => i.symbol === selected.symbol)}
          live={live}
          charts={charts}
          onWatch={watch}
          onTrade={(symbol, quote) => setTradeForm(tradeDraft(symbol, quote, selected.name))}
          onClose={() => setSelected(null)}
        />
      )}

      <section className="panel rounded-2xl p-5">
        <div className="mb-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-1" role="tablist" aria-label="Markets view">
            {VIEWS.map((v) => (
              <button
                key={v.id}
                type="button"
                role="tab"
                aria-selected={view === v.id}
                onClick={() => setView(v.id)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                  view === v.id ? 'bg-surface-3 text-fg' : 'text-fg-subtle hover:text-fg'
                }`}
              >
                {v.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-3">
            {pricesOn && <LiveBadge live={live} />}
            <button type="button" onClick={() => setTradeForm(tradeDraft())} className="btn-secondary text-sm">
              Add trade
            </button>
          </div>
        </div>
        {view === 'watchlist' ? (
          pricesOn ? (
            <Watchlist
              items={watchlist}
              prices={live.prices}
              sparklines={charts ? sparklines : null}
              onPick={setSelected}
              onRemove={unwatch}
            />
          ) : (
            <p className="py-8 text-center text-sm text-fg-subtle">The watchlist needs live prices.</p>
          )
        ) : (
          <Portfolio
            portfolio={livePortfolio}
            trades={trades}
            onPick={(s) => enabled && setSelected(s)}
            onDeleteTrade={deleteTrade}
          />
        )}
      </section>

      <p className="text-center text-xs text-fg-subtle">US stock prices stream live while the US market is open; other markets may be delayed. Not financial advice.</p>

      <Modal open={tradeForm !== null} title="Add trade" onClose={() => setTradeForm(null)}>
        {tradeForm && <TradeForm initial={tradeForm} onSave={saveTrade} onCancel={() => setTradeForm(null)} />}
      </Modal>
    </div>
  )
}
