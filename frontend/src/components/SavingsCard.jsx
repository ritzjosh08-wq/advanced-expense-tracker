import { useState } from 'react'
import { currencySymbol, formatMoney, formatMonth } from '../utils/format'
import ChartCard from './ChartCard'

// Small form for the user's monthly take-home income. Stops clicks reaching the
// card underneath, which would open the detail view.
export function IncomeForm({ income, onSave, compact = false }) {
  const [value, setValue] = useState(income ?? '')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSaving(true)
    try {
      await onSave(value === '' ? null : Number(value))
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} onClick={(event) => event.stopPropagation()} className="space-y-2">
      <label className="block text-sm text-fg-muted" htmlFor={compact ? 'income-compact' : 'income'}>
        Monthly take-home income ({currencySymbol()})
      </label>
      <div className="flex gap-2">
        <input
          id={compact ? 'income-compact' : 'income'}
          type="number"
          min="0"
          step="any"
          inputMode="decimal"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="e.g. 1850"
          className="w-40 rounded-lg border border-line-strong bg-canvas/60 px-3 py-2 text-fg focus:border-accent focus:ring-2 focus:ring-accent/25 focus:outline-none"
        />
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-ink hover:bg-accent-strong disabled:opacity-60"
        >
          {saving ? 'Saving…' : 'Save income'}
        </button>
      </div>
      {error && <p className="text-sm text-red-300">{error}</p>}
    </form>
  )
}

export default function SavingsCard({ plan, onSaveIncome, onExpand }) {
  const [editing, setEditing] = useState(false)
  if (!plan) return null

  const headline = plan.target ?? null
  const top = plan.opportunities.slice(0, 3)

  return (
    <ChartCard
      title="Savings plan"
      subtitle={`For ${formatMonth(plan.month, { long: true })}`}
      onExpand={onExpand}
      className="border-accent/30 bg-gradient-to-br from-surface to-surface-2/80"
    >
      <div className="grid gap-6 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div className="space-y-3">
          {headline !== null ? (
            <>
              <p className="text-sm text-fg-muted">You could save</p>
              <p
                className={`font-serif text-5xl tabular-nums ${Number(headline) >= 0 ? 'text-accent' : 'text-red-300'}`}
              >
                {formatMoney(headline)}
              </p>
              {plan.savings_rate !== null && Number(headline) > 0 && (
                <p className="text-sm text-fg-muted">That’s {plan.savings_rate}% of your income.</p>
              )}
            </>
          ) : (
            <p className="text-[15px] text-fg-muted">{plan.message}</p>
          )}

          {plan.income === null || editing ? (
            <IncomeForm
              income={plan.income}
              onSave={async (income) => {
                await onSaveIncome(income)
                setEditing(false)
              }}
            />
          ) : (
            <p className="text-sm text-fg-subtle">
              Income {formatMoney(plan.income)} a month.{' '}
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation()
                  setEditing(true)
                }}
                className="font-medium text-accent hover:underline"
              >
                Change
              </button>
            </p>
          )}
        </div>

        <div>
          {plan.can_save !== null && (
            <p className="mb-3 text-sm text-fg-muted">{plan.message}</p>
          )}
          {top.length > 0 ? (
            <>
              <p className="text-sm font-medium text-fg">
                Ways to save {formatMoney(plan.extra_savings)} more
              </p>
              <ul className="mt-2 divide-y divide-line">
                {top.map((item) => (
                  <li key={item.category} className="flex items-baseline justify-between gap-4 py-2 text-sm">
                    <span className="text-fg-muted">
                      Keep <span className="text-fg">{item.category}</span> under{' '}
                      {formatMoney(item.suggested_limit)}
                    </span>
                    <span className="shrink-0 font-medium text-emerald-300 tabular-nums">
                      +{formatMoney(item.saving)}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            plan.based_on_months > 0 && (
              <p className="text-sm text-fg-subtle">
                No obvious cut-backs: your spending is in line with your usual months.
              </p>
            )
          )}
        </div>
      </div>
    </ChartCard>
  )
}
