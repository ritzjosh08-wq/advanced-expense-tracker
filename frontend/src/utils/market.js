import { useEffect, useRef } from 'react'
import { formatMoney, todayISO } from './format'

export const RANGES = ['1D', '1W', '1M', '6M', '1Y', '5Y']
export const POLL_MS = 60_000

export function formatPrice(value, currency) {
  if (value === null || value === undefined) return '—'
  try {
    return formatMoney(value, currency)
  } catch {
    return Number(value).toFixed(2)
  }
}

// "+$1.20" / "−$1.20" (a true minus sign, so columns line up).
export function formatSigned(value, currency) {
  if (value === null || value === undefined) return '—'
  const number = Number(value)
  const text = formatPrice(Math.abs(number), currency)
  return number > 0 ? `+${text}` : number < 0 ? `−${text}` : text
}

export function formatPercent(value) {
  if (value === null || value === undefined) return '—'
  const number = Number(value)
  const text = `${Math.abs(number).toFixed(2)}%`
  return number > 0 ? `+${text}` : number < 0 ? `−${text}` : text
}

const COMPACT = new Intl.NumberFormat('en-GB', { notation: 'compact', maximumFractionDigits: 1 })
export function formatCompact(value) {
  return value === null || value === undefined ? '—' : COMPACT.format(Number(value))
}

export function formatQuantity(value) {
  return Number(value).toLocaleString('en-GB', { maximumFractionDigits: 6 })
}

export function tone(value) {
  const number = Number(value)
  if (!value || number === 0) return 'text-fg-muted'
  return number > 0 ? 'text-positive' : 'text-negative'
}

export function updatedLabel(iso) {
  if (!iso) return ''
  const when = new Date(iso)
  const minutes = Math.round((Date.now() - when.getTime()) / 60_000)
  if (minutes < 1) return 'Updated just now'
  if (minutes < 60) return `Updated ${minutes} min ago`
  return `Updated ${when.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}`
}

// Calls `callback` every `ms` while the tab is visible, and once on coming back to it.
export function usePolling(callback, ms = POLL_MS) {
  const saved = useRef(callback)
  useEffect(() => {
    saved.current = callback
  }, [callback])

  useEffect(() => {
    let timer = null
    const start = () => {
      if (timer === null) timer = window.setInterval(() => saved.current(), ms)
    }
    const stop = () => {
      window.clearInterval(timer)
      timer = null
    }
    const onVisibility = () => {
      if (document.hidden) stop()
      else {
        saved.current()
        start()
      }
    }
    if (!document.hidden) start()
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [ms])
}

// A blank trade, or one filled in from a stock's quote.
export function tradeDraft(symbol = '', quote = null, name = null) {
  return {
    symbol,
    name: quote?.name ?? name ?? null,
    side: 'buy',
    quantity: '',
    price: quote?.price ? String(Number(quote.price)) : '',
    fees: '',
    currency: quote?.currency ?? 'USD',
    trade_date: todayISO(),
  }
}
