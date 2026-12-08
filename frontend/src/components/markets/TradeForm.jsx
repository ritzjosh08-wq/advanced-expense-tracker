import { useState } from 'react'
import { todayISO } from '../../utils/format'
import { tradeDraft } from '../../utils/market'
import CurrencySelect from '../CurrencySelect'


export default function TradeForm({ initial, onSave, onCancel }) {
  const [form, setForm] = useState(initial ?? tradeDraft())
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const set = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await onSave({ ...form, symbol: form.symbol.trim().toUpperCase(), fees: form.fees || '0' })
    } catch (err) {
      setError(err.message)
      setSaving(false)
    }
  }

  const label = 'block text-xs text-fg-subtle mb-1'
  return (
    <form onSubmit={submit} className="space-y-4" aria-label="Add trade">
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="sm:col-span-2">
          <span className={label}>Symbol</span>
          <input required value={form.symbol} onChange={set('symbol')} className="field uppercase" placeholder="AAPL" maxLength={36} />
        </label>
        <fieldset>
          <legend className={label}>Side</legend>
          <div className="flex rounded-lg border border-line-strong p-0.5">
            {['buy', 'sell'].map((side) => (
              <label
                key={side}
                className={`flex-1 cursor-pointer rounded-md px-3 py-1.5 text-center text-sm capitalize has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent ${
                  form.side === side ? 'bg-surface-3 text-fg' : 'text-fg-subtle'
                }`}
              >
                <input type="radio" name="side" value={side} checked={form.side === side} onChange={set('side')} className="sr-only" />
                {side}
              </label>
            ))}
          </div>
        </fieldset>
        <label>
          <span className={label}>Quantity</span>
          <input required type="number" min="0" step="any" inputMode="decimal" value={form.quantity} onChange={set('quantity')} className="field tabular-nums" />
        </label>
        <label>
          <span className={label}>Price per share</span>
          <input required type="number" min="0" step="any" inputMode="decimal" value={form.price} onChange={set('price')} className="field tabular-nums" />
        </label>
        <label>
          <span className={label}>Fees</span>
          <input type="number" min="0" step="any" inputMode="decimal" value={form.fees} onChange={set('fees')} placeholder="0" className="field tabular-nums" />
        </label>
        <label>
          <span className={label}>Currency</span>
          <CurrencySelect
            value={form.currency}
            onChange={(currency) => setForm((f) => ({ ...f, currency }))}
            aria-label="Currency"
            className="field"
          />
        </label>
        <label>
          <span className={label}>Date</span>
          <input required type="date" max={todayISO()} value={form.trade_date} onChange={set('trade_date')} className="field" />
        </label>
      </div>
      {error && <p className="notice-negative">{error}</p>}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="btn-secondary text-sm">
          Cancel
        </button>
        <button type="submit" disabled={saving} className="btn-primary text-sm">
          {saving ? 'Saving…' : form.side === 'buy' ? 'Save buy' : 'Save sale'}
        </button>
      </div>
    </form>
  )
}
