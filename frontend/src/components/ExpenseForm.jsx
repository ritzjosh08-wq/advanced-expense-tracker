import { useEffect, useRef, useState } from 'react'
import { formatDate, formatMoney, todayISO } from '../utils/format'
import { decimalsOf, useCurrencies } from '../utils/currencies'
import CurrencySelect from './CurrencySelect'

const inputClass =
  'mt-1 w-full rounded-lg border border-line-strong px-3 py-2 focus:border-accent focus:outline-none'

const SUGGEST_DELAY_MS = 400
const SUGGEST_MIN_CONFIDENCE = 0.5
const RATE_DELAY_MS = 300

export default function ExpenseForm({
  initial,
  categories,
  baseCurrency = 'GBP',
  onSave,
  onCancel,
  onSuggest,
  onRate,
}) {
  const [amount, setAmount] = useState(initial?.original_amount ?? '')
  const [currency, setCurrency] = useState(initial?.currency ?? baseCurrency)
  // Typed by the user; empty means "look it up for the date".
  const [manualRate, setManualRate] = useState('')
  const [lookedUp, setLookedUp] = useState(null) // { key, rate } or { key, error }
  const [category, setCategory] = useState(initial?.category.name ?? '')
  const [note, setNote] = useState(initial?.note ?? '')
  const [expenseDate, setExpenseDate] = useState(initial?.expense_date ?? todayISO())
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const [suggestion, setSuggestion] = useState(null)
  // The category we filled in automatically; the user typing their own wins.
  const autoFilled = useRef(null)

  const isEditing = Boolean(initial)
  const currencies = useCurrencies()
  const decimals = decimalsOf(currencies, currency)
  const foreign = currency !== baseCurrency
  const rateKey = `${currency}|${expenseDate}`

  // Fetch the rate for the chosen currency and date, to show the converted amount.
  useEffect(() => {
    if (!foreign || !onRate || !expenseDate) return
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const result = await onRate(currency, expenseDate)
        if (!cancelled) setLookedUp({ key: rateKey, rate: Number(result.rate) })
      } catch (err) {
        if (!cancelled) setLookedUp({ key: rateKey, error: err.message })
      }
    }, RATE_DELAY_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [foreign, currency, expenseDate, rateKey, onRate])

  const current = foreign && lookedUp?.key === rateKey ? lookedUp : null
  const rate = Number(manualRate) > 0 ? Number(manualRate) : current?.rate

  // Predict the category from the note as the user types ("Tesco" -> Food).
  useEffect(() => {
    if (!onSuggest || note.trim().length < 2) return
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const result = await onSuggest(note.trim())
        if (cancelled) return
        if (!result.category || result.confidence < SUGGEST_MIN_CONFIDENCE) {
          setSuggestion(null)
          return
        }
        setSuggestion(result)
        setCategory((current) => {
          if (current === '' || current === autoFilled.current) {
            autoFilled.current = result.category
            return result.category
          }
          return current
        })
      } catch {
        // Suggestions are optional; ignore failures.
      }
    }, SUGGEST_DELAY_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [note, onSuggest])

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSaving(true)
    try {
      const expense = {
        amount,
        currency,
        category,
        note: note || null,
        expense_date: expenseDate,
      }
      if (foreign && Number(manualRate) > 0) expense.exchange_rate = manualRate
      await onSave(expense)
      if (!isEditing) {
        setAmount('')
        setManualRate('')
        setNote('')
        setSuggestion(null)
        if (category === autoFilled.current) setCategory('')
        autoFilled.current = null
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="glass space-y-4 rounded-2xl p-5">
      <h2 className="text-lg font-semibold text-fg">
        {isEditing ? 'Edit expense' : 'Add expense'}
      </h2>

      {error && <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="expense-amount" className="text-sm text-fg-muted">
            Amount
          </label>
          <div className="flex gap-2">
            <input
              id="expense-amount"
              type="number"
              step={10 ** -decimals}
              min={10 ** -decimals}
              required
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              className={`${inputClass} min-w-0 flex-1`}
            />
            <CurrencySelect
              value={currency}
              onChange={(code) => {
                setCurrency(code)
                setManualRate('')
              }}
              aria-label="Currency"
              className="mt-1 w-24 shrink-0 rounded-lg border border-line-strong bg-surface-2 px-3 py-2"
            />
          </div>
          {foreign && (
            <p className="mt-1 text-xs text-fg-subtle" aria-live="polite">
              {current?.error
                ? 'No rate found for this date. Enter one below.'
                : rate && Number(amount) > 0
                  ? `≈ ${formatMoney(Number(amount) * rate, baseCurrency)} (1 ${currency} = ${Number(rate.toPrecision(5))} ${baseCurrency} on ${formatDate(expenseDate)})`
                  : `Converted to ${baseCurrency} at the rate on the expense date.`}
            </p>
          )}
        </div>

        <label className="block">
          <span className="text-sm text-fg-muted">Note (e.g. “Tesco”)</span>
          <input
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className={inputClass}
          />
        </label>

        <label className="block">
          <span className="text-sm text-fg-muted">Category</span>
          <input
            list="category-options"
            required
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            className={inputClass}
          />
          <datalist id="category-options">
            {categories.map((c) => (
              <option key={c.id} value={c.name} />
            ))}
          </datalist>
          {suggestion && note.trim().length >= 2 && (
            category === suggestion.category ? (
              <span className="mt-1 block text-xs text-fg-subtle">
                ✨ Suggested from the note ({Math.round(suggestion.confidence * 100)}% sure)
              </span>
            ) : (
              <button
                type="button"
                onClick={() => {
                  autoFilled.current = suggestion.category
                  setCategory(suggestion.category)
                }}
                className="mt-1 block text-xs text-accent hover:underline"
              >
                ✨ Use suggestion: {suggestion.category}
              </button>
            )
          )}
        </label>

        <label className="block">
          <span className="text-sm text-fg-muted">Date</span>
          <input
            type="date"
            required
            value={expenseDate}
            onChange={(event) => setExpenseDate(event.target.value)}
            className={inputClass}
          />
        </label>

        {foreign && (
          <label className="block">
            <span className="text-sm text-fg-muted">
              {baseCurrency} per {currency} (optional)
            </span>
            <input
              type="number"
              step="any"
              min="0"
              value={manualRate}
              placeholder={current?.rate ? String(current.rate) : 'Looked up for the date'}
              onChange={(event) => setManualRate(event.target.value)}
              className={inputClass}
            />
            <span className="mt-1 block text-xs text-fg-subtle">
              Leave empty to use the rate on the expense date.
            </span>
          </label>
        )}
      </div>

      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50"
        >
          {saving ? 'Saving…' : isEditing ? 'Save changes' : 'Add expense'}
        </button>
        {isEditing && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-line-strong px-4 py-2 hover:bg-surface-2"
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}