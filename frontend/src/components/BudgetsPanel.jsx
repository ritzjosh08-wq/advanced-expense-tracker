import { useState } from 'react'
import { formatMoney, formatMonth } from '../utils/format'

const inputClass =
  'mt-1 w-full rounded-lg border border-line-strong px-3 py-2 focus:border-accent focus:outline-none'

const STATUS = {
  ok: { label: 'On track', icon: '✓', bar: 'bg-emerald-600', text: 'text-emerald-300' },
  warning: { label: 'Close to limit', icon: '!', bar: 'bg-amber-500', text: 'text-amber-300' },
  over: { label: 'Over budget', icon: '✕', bar: 'bg-red-600', text: 'text-red-300' },
}

export default function BudgetsPanel({ report, month, onMonthChange, categories, onSave, onDelete }) {
  const [category, setCategory] = useState('')
  const [amount, setAmount] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSaving(true)
    try {
      await onSave(category, Number(amount))
      setCategory('')
      setAmount('')
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  function edit(row) {
    setCategory(row.category)
    setAmount(row.limit)
  }

  const budgets = report?.budgets ?? []

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl bg-surface p-5 border border-line">
        <div>
          <h2 className="text-lg font-semibold text-fg">Set a monthly budget</h2>
          <p className="text-sm text-fg-subtle">
            One limit per category. Setting a category again updates its limit.
          </p>
        </div>
        {error && <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{error}</p>}
        <div className="grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
          <label className="block">
            <span className="text-sm text-fg-muted">Category</span>
            <input
              list="budget-category-options"
              required
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              className={inputClass}
            />
            <datalist id="budget-category-options">
              {categories.map((c) => (
                <option key={c.id} value={c.name} />
              ))}
            </datalist>
          </label>
          <label className="block">
            <span className="text-sm text-fg-muted">Monthly limit (£)</span>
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
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-accent px-4 py-2 font-medium text-accent-ink hover:bg-accent-strong disabled:opacity-50"
          >
            {saving ? 'Saving…' : 'Save budget'}
          </button>
        </div>
      </form>

      <section className="rounded-2xl bg-surface p-5 border border-line">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-fg">
            {formatMonth(month, { long: true })}
          </h2>
          <label className="flex items-center gap-2 text-sm text-fg-muted">
            Month
            <input
              type="month"
              value={month}
              onChange={(event) => event.target.value && onMonthChange(event.target.value)}
              className="rounded-lg border border-line-strong px-2 py-1"
            />
          </label>
        </div>

        {budgets.length === 0 ? (
          <p className="py-8 text-center text-sm text-fg-subtle">
            No budgets yet. Add one above to get alerts when you overspend.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-line">
            {budgets.map((row) => {
              const style = STATUS[row.status]
              return (
                <li key={row.budget_id} className="py-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="font-medium text-fg">{row.category}</span>
                    <span className={`text-sm font-medium ${style.text}`}>
                      <span aria-hidden="true">{style.icon} </span>
                      {style.label}
                    </span>
                  </div>
                  <div
                    className="mt-2 h-2.5 overflow-hidden rounded-full bg-surface-2"
                    role="progressbar"
                    aria-valuenow={Math.round(row.percentage)}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label={`${row.category} budget used`}
                  >
                    <div
                      className={`h-full rounded-full ${style.bar}`}
                      style={{ width: `${Math.min(row.percentage, 100)}%` }}
                    />
                  </div>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span className="text-fg-muted tabular-nums">
                      {formatMoney(row.spent)} of {formatMoney(row.limit)} ·{' '}
                      {Number(row.remaining) >= 0
                        ? `${formatMoney(row.remaining)} left`
                        : `${formatMoney(-Number(row.remaining))} over`}
                    </span>
                    <span className="space-x-3">
                      <button
                        type="button"
                        onClick={() => edit(row)}
                        className="text-fg-muted hover:text-fg"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => onDelete(row)}
                        className="text-red-400 hover:text-red-300"
                      >
                        Delete
                      </button>
                    </span>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </section>
    </div>
  )
}
