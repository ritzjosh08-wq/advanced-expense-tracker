import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { API_URL } from '../api'

// Real-time prices for US stocks over the API's /market/live WebSocket (Finnhub upstream).
// The socket is open only while `active` is true and the tab is visible, and reconnects with
// backoff. Non-US symbols (e.g. "VOD:LSE") are skipped: they stay on delayed quotes.

const US_SYMBOL = /^[A-Z][A-Z.-]{0,9}$/
const LIVE_URL = `${API_URL.replace(/^http/, 'ws')}/market/live`
const NOT_SIGNED_IN = 4401
const ORIGIN_REFUSED = 1008

function subscribeVisibility(callback) {
  document.addEventListener('visibilitychange', callback)
  return () => document.removeEventListener('visibilitychange', callback)
}

function usePageVisible() {
  return useSyncExternalStore(subscribeVisibility, () => !document.hidden, () => true)
}

export function liveSymbols(symbols) {
  return [...new Set(symbols.filter((s) => US_SYMBOL.test(s)))].sort()
}

/**
 * @returns {{ prices: Record<string, {symbol, price, change, change_percent, time}>,
 *            status: {live: boolean, market_open: boolean, provider: string|null} | null,
 *            connected: boolean }}
 */
export function useLivePrices(token, symbols, active = true) {
  const visible = usePageVisible()
  const wanted = liveSymbols(symbols ?? []).join(',')
  const [prices, setPrices] = useState({})
  const [status, setStatus] = useState(null)
  const [connected, setConnected] = useState(false)
  const socket = useRef(null)
  const wantedRef = useRef(wanted)

  const open = Boolean(token) && active && visible && wanted !== ''

  useEffect(() => {
    wantedRef.current = wanted
    const ws = socket.current
    if (ws?.readyState === WebSocket.OPEN && ws.ready) {
      ws.send(JSON.stringify({ type: 'subscribe', symbols: wanted ? wanted.split(',') : [] }))
    }
  }, [wanted])

  useEffect(() => {
    if (!open) return undefined
    let stopped = false
    let attempt = 0
    let timer = null

    const connect = () => {
      const ws = new WebSocket(LIVE_URL)
      socket.current = ws
      ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token }))
      ws.onmessage = (event) => {
        let message
        try {
          message = JSON.parse(event.data)
        } catch {
          return
        }
        if (message.type === 'ready') {
          attempt = 0
          ws.ready = true
          setConnected(true)
          setStatus(message.status)
          ws.send(JSON.stringify({ type: 'subscribe', symbols: wantedRef.current.split(',') }))
        } else if (message.type === 'status') {
          setStatus(message.status)
        } else if (message.type === 'tick') {
          setPrices((current) => ({ ...current, [message.symbol]: message }))
        }
      }
      ws.onclose = (event) => {
        if (socket.current === ws) socket.current = null
        setConnected(false)
        if (stopped || event.code === NOT_SIGNED_IN || event.code === ORIGIN_REFUSED) return
        const delay = Math.min(30_000, 1000 * 2 ** attempt) * (1 + Math.random() * 0.2)
        attempt += 1
        timer = window.setTimeout(connect, delay)
      }
    }

    connect()
    return () => {
      stopped = true
      window.clearTimeout(timer)
      socket.current?.close(1000)
      socket.current = null
    }
  }, [open, token])

  return { prices, status, connected: open && connected }
}

/** 'live' | 'closed' | 'delayed', for the badge. */
export function liveState(live) {
  if (live.status?.market_open === false) return 'closed'
  if (live.connected && live.status?.live) return 'live'
  return 'delayed'
}

/** A quote with the latest live tick applied (price, and the day's change when known). */
export function withLive(quote, tick) {
  if (!tick) return quote
  return {
    ...quote,
    currency: quote?.currency ?? 'USD', // the stream is US stocks only
    price: tick.price,
    change: tick.change ?? quote?.change,
    percent_change: tick.change_percent ?? quote?.percent_change,
    live: true,
  }
}

/** The portfolio revalued at live prices (each holding keeps its own FX rate to the base). */
export function portfolioWithLive(portfolio, prices) {
  if (!portfolio || !prices || Object.keys(prices).length === 0) return portfolio
  let changed = false
  let unrealisedDelta = 0
  let dayDelta = 0
  const holdings = portfolio.holdings.map((h) => {
    const tick = prices[h.symbol]
    if (!tick) return h
    const quantity = Number(h.quantity)
    const oldValue = Number(h.market_value)
    const rate = oldValue ? Number(h.market_value_base) / oldValue : 1
    const price = Number(tick.price)
    const value = quantity * price
    const priceDelta = price - Number(h.price)
    // The day's move: from the previous close when known, else from the last quote (a trade price
    // used for want of a quote says nothing about today).
    const dayChange =
      tick.change != null
        ? quantity * Number(tick.change)
        : Number(h.day_change) + (h.price_from_quote ? quantity * priceDelta : 0)
    unrealisedDelta += quantity * priceDelta * rate
    dayDelta += (dayChange - Number(h.day_change)) * rate
    changed = true
    const cost = Number(h.cost)
    const unrealised = value - cost
    return {
      ...h,
      price,
      price_from_quote: true,
      stale: false,
      live: true,
      market_value: value,
      market_value_base: value * rate,
      unrealised,
      unrealised_percent: cost ? (unrealised / cost) * 100 : null,
      day_change: dayChange,
    }
  })
  if (!changed) return portfolio
  const total = holdings.reduce((sum, h) => sum + Number(h.market_value_base), 0)
  const unrealised = Number(portfolio.unrealised) + unrealisedDelta
  const dayChange = Number(portfolio.day_change) + dayDelta
  const previous = total - dayChange
  return {
    ...portfolio,
    total_value: total,
    unrealised,
    unrealised_percent: Number(portfolio.total_cost) ? (unrealised / Number(portfolio.total_cost)) * 100 : null,
    day_change: dayChange,
    day_change_percent: previous ? (dayChange / previous) * 100 : null,
    holdings: holdings.map((h) => ({ ...h, allocation: total ? (Number(h.market_value_base) / total) * 100 : 0 })),
  }
}

const NEW_YORK = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/New_York',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})

/** A tick's time as "YYYY-MM-DD HH:MM:SS" New York time, like the 1D chart's points. */
export function exchangeTime(iso) {
  const parts = Object.fromEntries(NEW_YORK.formatToParts(new Date(iso)).map((p) => [p.type, p.value]))
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second}`
}
