import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarCheck, RotateCcw, X } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api'
import CategoryBadge from './CategoryBadge'

const chipButton =
  'rounded p-0.5 text-fg-subtle hover:bg-surface-3 hover:text-fg focus-visible:outline-2 focus-visible:outline-accent'

// "Expected items": the rules that keep planned spending out of Unusual expenses, and the
// essential categories (rent, bills...) that are never flagged. Both can be edited here.
export default function ExpectedSettings({ token, categories = [] }) {
  const queryClient = useQueryClient()
  const settings = useQuery({ queryKey: ['expected-rules'], queryFn: () => api.getExpectedRules(token) })
  const [adding, setAdding] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function update(changes) {
    setBusy(true)
    setError('')
    try {
      queryClient.setQueryData(['expected-rules'], await api.updateExpectedRules(token, changes))
      // Unusual expenses and the expenses list change with the rules.
      queryClient.invalidateQueries({ predicate: (q) => !['expected-rules', 'assistant-status'].includes(q.queryKey[0]) })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const data = settings.data
  const essential = data?.essential_categories ?? []
  const isDefault =
    data && essential.length === data.default_essential_categories.length &&
    essential.every((c) => data.default_essential_categories.includes(c))
  const addable = categories
    .map((c) => c.name)
    .filter((name) => !essential.some((e) => e.toLowerCase() === name.toLowerCase()))

  return (
    <section aria-labelledby="expected-heading" className="glass space-y-6 rounded-2xl p-6">
      <div>
        <h2 id="expected-heading" className="flex items-center gap-2 text-lg font-semibold text-fg">
          <CalendarCheck size={18} aria-hidden="true" className="text-fg-muted" />
          Expected items
        </h2>
        <p className="mt-1 text-sm text-fg-muted">
          Planned spending that never shows in Unusual expenses. It still counts in your totals and forecast.
        </p>
      </div>

      {settings.isPending && <p className="text-sm text-fg-subtle">Loading…</p>}
      {settings.isError && <p className="text-sm text-negative">{settings.error.message}</p>}

      {data && (
        <>
          <div>
            <h3 className="text-sm font-medium text-fg">Your rules</h3>
            {data.rules.length === 0 ? (
              <p className="mt-2 text-sm text-fg-subtle">
                None yet. Choose “Mark as expected” on an unusual expense, then “Always for…”.
              </p>
            ) : (
              <ul className="mt-2 divide-y divide-line rounded-xl border border-line">
                {data.rules.map((rule) => (
                  <li key={rule.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                    <span className="min-w-0">
                      <span className="block truncate text-fg">
                        {rule.kind === 'category' ? (
                          <>
                            Every <CategoryBadge name={categoryName(rule.value, categories)} className="align-middle" textClassName="text-fg" /> expense
                          </>
                        ) : (
                          <>Payments to {rule.value.toUpperCase()}</>
                        )}
                      </span>
                      {rule.label && <span className="block truncate text-xs text-fg-subtle">{rule.label}</span>}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => update({ remove_rule_ids: [rule.id] })}
                      className="shrink-0 rounded-md border border-line-strong px-2.5 py-1 text-xs text-fg-muted hover:bg-surface-2 hover:text-fg disabled:opacity-50"
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h3 className="text-sm font-medium text-fg">Essential categories</h3>
              {!isDefault && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => update({ reset_essential_categories: true })}
                  className="inline-flex items-center gap-1 text-xs text-fg-muted hover:text-fg disabled:opacity-50"
                >
                  <RotateCcw size={12} aria-hidden="true" /> Restore defaults
                </button>
              )}
            </div>
            <p className="mt-1 text-xs text-fg-subtle">Fixed costs such as rent and bills are never flagged as unusual.</p>
            <ul className="mt-3 flex flex-wrap gap-2">
              {essential.map((name) => (
                <li key={name} className="inline-flex items-center gap-1 rounded-full border border-line bg-surface-2/60 py-1 pr-1.5 pl-1.5 text-sm">
                  <CategoryBadge name={name} textClassName="text-fg" />
                  <button
                    type="button"
                    disabled={busy}
                    aria-label={`Remove ${name} from essential categories`}
                    onClick={() => update({ essential_categories: essential.filter((c) => c !== name) })}
                    className={chipButton}
                  >
                    <X size={13} aria-hidden="true" />
                  </button>
                </li>
              ))}
              {essential.length === 0 && <li className="text-sm text-fg-subtle">None: every category can be flagged.</li>}
            </ul>
            {addable.length > 0 && (
              <form
                className="mt-3 flex flex-wrap items-end gap-2"
                onSubmit={(event) => {
                  event.preventDefault()
                  if (adding) update({ essential_categories: [...essential, adding] }).then(() => setAdding(''))
                }}
              >
                <label className="text-xs text-fg-muted">
                  Add a category
                  <select
                    value={adding}
                    onChange={(event) => setAdding(event.target.value)}
                    className="mt-1 block rounded-lg border border-line-strong bg-surface-2 px-3 py-1.5 text-sm text-fg focus:border-accent focus:outline-none"
                  >
                    <option value="">Choose…</option>
                    {addable.map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="submit"
                  disabled={!adding || busy}
                  className="rounded-lg border border-line-strong px-3 py-1.5 text-sm text-fg-muted hover:bg-surface-2 hover:text-fg disabled:opacity-50"
                >
                  Add
                </button>
              </form>
            )}
          </div>
        </>
      )}
      {error && <p className="text-sm text-negative" role="alert">{error}</p>}
    </section>
  )
}

// Rules store category names in lower case; show the name as the user wrote it.
function categoryName(value, categories) {
  return categories.find((c) => c.name.toLowerCase() === value)?.name ?? value.replace(/^./, (c) => c.toUpperCase())
}
