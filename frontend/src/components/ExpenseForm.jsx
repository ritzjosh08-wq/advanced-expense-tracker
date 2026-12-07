import { useEffect, useRef, useState } from 'react'
import { todayISO } from '../utils/format'

const inputClass =
  'mt-1 w-full rounded-lg border border-line-strong px-3 py-2 focus:border-accent focus:outline-none'

const SUGGEST_DELAY_MS = 400
const SUGGEST_MIN_CONFIDENCE = 0.5

export default function ExpenseForm({ initial, categories, onSave, onCancel, onSuggest }) {
  const [amount, setAmount] = useState(initial?.amount ?? '')
  const [category, setCategory] = useState(initial?.category.name ?? '')
  const [note, setNote] = useState(initial?.note ?? '')
  const [expenseDate, setExpenseDate] = useState(initial?.expense_date ?? todayISO())
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const [suggestion, setSuggestion] = useState(null)
  // The category we filled in automatically; the user typing their own wins.
  const autoFilled = useRef(null)

  const isEditing = Boolean(initial)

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
      await onSave({
        amount: Number(amount),
        category,
        note: note || null,
        expense_date: expenseDate,
      })
      if (!isEditing) {
        setAmount('')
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
    <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl bg-surface p-5 border border-line">
      <h2 className="text-lg font-semibold text-fg">
        {isEditing ? 'Edit expense' : 'Add expense'}
      </h2>

      {error && <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="text-sm text-fg-muted">Amount (£)</span>
          <input
            type="number"
            step="0.01"
            min="0.01"
            required
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            className={inputClass}
          />
        </label>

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