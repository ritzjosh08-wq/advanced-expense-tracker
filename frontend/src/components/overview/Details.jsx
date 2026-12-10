import CategoryIconPicker from '../CategoryIconPicker'
import ExpectedMenu from '../ExpectedMenu'
import { useState } from 'react'
import { buildSlices, fillMonths } from '../../utils/chartData'
import { formatDate, formatMoney, formatMonth } from '../../utils/format'
import { Donut } from '../CategoryPieChart'
import { forecastChange, MODEL_NAMES } from '../../utils/insights'
import { LineChart } from '../MonthlyLineChart'
import { IncomeForm } from '../SavingsCard'

const th = 'px-3 py-2 text-left text-xs font-medium text-fg-subtle'
const td = 'px-3 py-2.5'

function Stat({ label, value, note }) {
  return (
    <div className="rounded-xl border border-line bg-surface-2/60 px-4 py-3">
      <p className="text-xs text-fg-subtle">{label}</p>
      <p className="mt-1 font-serif text-2xl text-fg tabular-nums">{value}</p>
      {note && <p className="text-xs text-fg-subtle">{note}</p>}
    </div>
  )
}


// ---------- Spending by category ----------

export function CategoryDetail({ byCategory, colors, expenses }) {
  const [active, setActive] = useState(null)
  const [selected, setSelected] = useState(byCategory[0]?.category ?? null)
  const slices = buildSlices(byCategory, colors)
  const sliceIndex = new Map(slices.map((s, i) => [s.category, i]))
  const total = byCategory.reduce((sum, row) => sum + Number(row.total), 0)
  const count = byCategory.reduce((sum, row) => sum + row.count, 0)
  const largest = expenses
    .filter((e) => e.category.name === selected)
    .sort((a, b) => Number(b.amount) - Number(a.amount))
    .slice(0, 5)

  if (byCategory.length === 0) return <p className="text-fg-subtle">No spending for these filters.</p>

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Total spent" value={formatMoney(total)} />
        <Stat label="Categories" value={byCategory.length} />
        <Stat label="Biggest category" value={byCategory[0].category} note={`${byCategory[0].percentage}% of spending`} />
      </div>

      <div className="grid items-start gap-8 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Donut slices={slices} active={active} onActive={setActive} className="mx-auto w-64 lg:w-72" />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-line">
              <tr>
                <th className={th}>Category</th>
                <th className={`${th} text-right`}>Expenses</th>
                <th className={`${th} text-right`}>Average</th>
                <th className={`${th} text-right`}>Share</th>
                <th className={`${th} text-right`}>Total</th>
              </tr>
            </thead>
            <tbody>
              {byCategory.map((row) => {
                const index = sliceIndex.get(row.category) ?? sliceIndex.get([...sliceIndex.keys()].find((k) => k.startsWith('Other')))
                return (
                  <tr
                    key={row.category}
                    onMouseEnter={() => setActive(index ?? null)}
                    onMouseLeave={() => setActive(null)}
                    onClick={() => setSelected(row.category)}
                    className={`cursor-pointer border-b border-line/60 ${
                      selected === row.category ? 'bg-accent/10' : 'hover:bg-surface-2'
                    }`}
                  >
                    <td className={td}>
                      <span className="flex items-center gap-2">
                        <span onClick={(event) => event.stopPropagation()}>
                          <CategoryIconPicker name={row.category} size="xs" color={slices[index]?.color ?? 'var(--series-other)'} />
                        </span>
                        <span className="text-fg">{row.category}</span>
                      </span>
                    </td>
                    <td className={`${td} text-right text-fg-muted tabular-nums`}>{row.count}</td>
                    <td className={`${td} text-right text-fg-muted tabular-nums`}>
                      {formatMoney(Number(row.total) / row.count)}
                    </td>
                    <td className={`${td} text-right text-fg-muted tabular-nums`}>{row.percentage}%</td>
                    <td className={`${td} text-right font-medium text-fg tabular-nums`}>{formatMoney(row.total)}</td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot>
              <tr>
                <td className={`${td} text-fg-subtle`}>All categories</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>{count}</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>{formatMoney(count ? total / count : 0)}</td>
                <td className={`${td} text-right text-fg-muted`}>100%</td>
                <td className={`${td} text-right font-medium text-fg tabular-nums`}>{formatMoney(total)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      {selected && (
        <section>
          <h3 className="font-serif text-lg text-fg">Largest expenses in {selected}</h3>
          {largest.length === 0 ? (
            <p className="mt-3 text-sm text-fg-subtle">None in the current list.</p>
          ) : (
            <ul className="mt-3 divide-y divide-line">
              {largest.map((e) => (
                <li key={e.id} className="flex items-baseline justify-between gap-4 py-2 text-sm">
                  <span className="text-fg-muted">
                    {formatDate(e.expense_date)}
                    {e.note && <span className="text-fg">, {e.note}</span>}
                  </span>
                  <span className="font-medium text-fg tabular-nums">{formatMoney(e.amount)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}

// ---------- Monthly spending ----------

export function MonthlyDetail({ monthly }) {
  const months = fillMonths(monthly)
  if (months.length === 0) return <p className="text-fg-subtle">No spending for these filters.</p>

  const totals = months.map((m) => Number(m.total))
  const average = totals.reduce((a, b) => a + b, 0) / totals.length
  const highest = months[totals.indexOf(Math.max(...totals))]
  const lowest = months[totals.indexOf(Math.min(...totals))]
  const rows = months.map((row, i) => {
    const previous = i > 0 ? Number(months[i - 1].total) : null
    const change = previous ? ((Number(row.total) - previous) / previous) * 100 : null
    return { ...row, change }
  })

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Average month" value={formatMoney(average)} note={`Over ${months.length} months`} />
        <Stat label="Highest month" value={formatMoney(highest.total)} note={formatMonth(highest.month, { long: true })} />
        <Stat label="Lowest month" value={formatMoney(lowest.total)} note={formatMonth(lowest.month, { long: true })} />
      </div>

      <LineChart months={months} height={300} />

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-line">
            <tr>
              <th className={th}>Month</th>
              <th className={`${th} text-right`}>Expenses</th>
              <th className={`${th} text-right`}>Average expense</th>
              <th className={`${th} text-right`}>Change</th>
              <th className={`${th} text-right`}>Total</th>
            </tr>
          </thead>
          <tbody>
            {[...rows].reverse().map((row) => (
              <tr key={row.month} className="border-b border-line/60">
                <td className={`${td} text-fg`}>{formatMonth(row.month, { long: true })}</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>{row.count}</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>
                  {row.count ? formatMoney(Number(row.total) / row.count) : '—'}
                </td>
                <td
                  className={`${td} text-right tabular-nums ${
                    row.change === null ? 'text-fg-subtle' : row.change > 0 ? 'text-negative' : 'text-positive'
                  }`}
                >
                  {row.change === null ? '—' : `${row.change > 0 ? '▲' : '▼'} ${Math.abs(row.change).toFixed(0)}%`}
                </td>
                <td className={`${td} text-right font-medium text-fg tabular-nums`}>{formatMoney(row.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ---------- Forecast ----------

export function ForecastDetail({ forecast }) {
  if (!forecast) return null
  const predicted = forecast.predicted == null ? null : Number(forecast.predicted)
  const change = forecastChange(forecast)
  const history = forecast.history
  const average = history.length ? history.reduce((s, m) => s + Number(m.total), 0) / history.length : null

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat
          label={`Forecast for ${formatMonth(forecast.month, { long: true })}`}
          value={predicted === null ? '—' : formatMoney(predicted)}
          note={change ? `${change.percent >= 0 ? 'Up' : 'Down'} ${Math.abs(change.percent).toFixed(0)}% on last month` : null}
        />
        <Stat label="Your average month" value={average === null ? '—' : formatMoney(average)} note={`Last ${history.length} full months`} />
        <Stat
          label={`So far in ${formatMonth(forecast.current_month, { long: true })}`}
          value={formatMoney(forecast.current_month_spent)}
          note="This month is still in progress"
        />
      </div>

      {history.length > 0 && predicted !== null ? (
        <div>
          <LineChart
            months={history}
            projection={{
              month: forecast.month,
              total: predicted,
              interval80: forecast.interval_80,
              interval95: forecast.interval_95,
            }}
            height={300}
          />
          <p className="mt-2 flex flex-wrap items-center gap-4 text-xs text-fg-subtle">
            <span className="flex items-center gap-1.5">
              <span className="h-0.5 w-5 bg-accent" aria-hidden="true" /> Full months
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-0 w-5 border-t-2 border-dashed border-accent" aria-hidden="true" /> Forecast
            </span>
            {forecast.interval_80 && (
              <>
                <span className="flex items-center gap-1.5">
                  <span className="h-3 w-5 rounded-sm bg-fg-muted/40" aria-hidden="true" /> 80% likely range
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-3 w-5 rounded-sm bg-fg-muted/15" aria-hidden="true" /> 95% likely range
                </span>
              </>
            )}
          </p>
        </div>
      ) : (
        <p className="text-fg-subtle">Needs one full month of expenses.</p>
      )}

      {forecast.backtest && <BacktestTable backtest={forecast.backtest} />}
    </div>
  )
}

function BacktestTable({ backtest }) {
  const naive = backtest.models.find((m) => m.method === 'naive')
  return (
    <section>
      <h3 className="font-serif text-lg text-fg">Backtest</h3>
      <p className="text-sm text-fg-subtle tabular-nums">Last {backtest.months_tested} months, two months ahead</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-line">
            <tr>
              <th className={th}>Model</th>
              <th className={`${th} text-right`}>Average miss</th>
              <th className={`${th} text-right`}>Average miss (%)</th>
            </tr>
          </thead>
          <tbody>
            {backtest.models.map((model) => (
              <tr
                key={model.method}
                className={`border-b border-line/60 ${model.method === backtest.chosen ? 'bg-accent/10' : ''}`}
              >
                <td className={`${td} text-fg`}>
                  {MODEL_NAMES[model.method]}
                  {model.method === backtest.chosen && <span className="ml-2 text-xs text-accent">used</span>}
                  {model.method === 'naive' && <span className="ml-2 text-xs text-fg-subtle">baseline</span>}
                </td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>{formatMoney(model.mae)}</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>
                  {model.mape == null ? '—' : `${model.mape}%`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {backtest.skill != null && naive && (
        <p className="mt-2 text-sm text-fg-muted">
          {backtest.skill > 0
            ? `${Math.round(backtest.skill * 100)}% better than the naive baseline`
            : 'Not yet better than the naive baseline'}
        </p>
      )}
    </section>
  )
}

// ---------- Unusual expenses ----------

export function AnomaliesDetail({ anomalies, onExpected }) {
  return (
    <div className="space-y-6">
      {anomalies.length === 0 ? (
        <p className="text-fg-subtle">Nothing unusual right now. Rent, bills and other expected items are left out.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-line">
              <tr>
                <th className={th}>Date</th>
                <th className={th}>Category</th>
                <th className={th}>Note</th>
                <th className={th}>Why it stands out</th>
                <th className={`${th} text-right`}>Usually</th>
                <th className={`${th} text-right`}>Times usual</th>
                <th className={`${th} text-right`}>Amount</th>
                {onExpected && <th className={th}><span className="sr-only">Actions</span></th>}
              </tr>
            </thead>
            <tbody>
              {anomalies.map((item) => (
                <tr key={item.expense.id} className="border-b border-line/60">
                  <td className={`${td} whitespace-nowrap text-fg-muted`}>{formatDate(item.expense.expense_date)}</td>
                  <td className={`${td} text-fg`}>{item.expense.category.name}</td>
                  <td className={`${td} text-fg-muted`}>{item.expense.note}</td>
                  <td className={`${td} text-xs text-fg-subtle`}>
                    <ul className="space-y-0.5">
                      {(item.reasons ?? [item.reason]).map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </td>
                  <td className={`${td} text-right text-fg-muted tabular-nums`}>{formatMoney(item.typical)}</td>
                  <td className={`${td} text-right font-medium text-warning tabular-nums`}>{item.ratio}×</td>
                  <td className={`${td} text-right font-medium text-fg tabular-nums`}>{formatMoney(item.expense.amount)}</td>
                  {onExpected && (
                    <td className={`${td} text-right whitespace-nowrap`}>
                      <ExpectedMenu expense={item.expense} onMark={onExpected} />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ---------- Savings plan ----------


export function SavingsDetail({ plan, onSaveIncome }) {
  if (!plan) return null

  return (
    <div className="space-y-8">
      {plan.can_save !== null ? (
        <div className="grid items-stretch gap-3 sm:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr]">
          <Stat label="Monthly income" value={formatMoney(plan.income)} />
          <span className="self-center text-center text-2xl text-fg-subtle" aria-hidden="true">−</span>
          <Stat label="Expected spending" value={formatMoney(plan.expected_spending)} note="Next month’s forecast" />
          <span className="self-center text-center text-2xl text-fg-subtle" aria-hidden="true">+</span>
          <Stat label="From cut-backs" value={formatMoney(plan.extra_savings)} note={`${plan.opportunities.length} suggestions`} />
          <span className="self-center text-center text-2xl text-fg-subtle" aria-hidden="true">=</span>
          <div className="rounded-xl border border-accent/40 bg-accent/10 px-4 py-3">
            <p className="text-xs text-accent">You could save</p>
            <p className="mt-1 font-serif text-2xl text-accent tabular-nums">{formatMoney(plan.target)}</p>
            {plan.savings_rate !== null && <p className="text-xs text-fg-subtle">{plan.savings_rate}% of income</p>}
          </div>
        </div>
      ) : (
        <p className="text-fg-muted">{plan.message}</p>
      )}

      <div className="max-w-md">
        <IncomeForm income={plan.income} onSave={onSaveIncome} compact />
      </div>

      <section>
        <h3 className="font-serif text-lg text-fg">Cut-backs</h3>
        {plan.opportunities.length === 0 ? (
          <p className="mt-2 text-sm text-fg-subtle">
            No cut-backs found.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-line">
                <tr>
                  <th className={th}>Category</th>
                  <th className={`${th} text-right`}>Usual month</th>
                  <th className={`${th} text-right`}>Recently</th>
                  <th className={`${th} text-right`}>Suggested limit</th>
                  <th className={`${th} text-right`}>Saving</th>
                </tr>
              </thead>
              <tbody>
                {plan.opportunities.map((item) => (
                  <tr key={item.category} className="border-b border-line/60 align-top">
                    <td className={td}>
                      <p className="text-fg">{item.category}</p>
                      <p className="mt-0.5 max-w-sm text-xs text-fg-subtle">{item.reason}</p>
                    </td>
                    <td className={`${td} text-right text-fg-muted tabular-nums`}>{formatMoney(item.typical)}</td>
                    <td className={`${td} text-right text-fg-muted tabular-nums`}>{formatMoney(item.recent)}</td>
                    <td className={`${td} text-right text-fg tabular-nums`}>{formatMoney(item.suggested_limit)}</td>
                    <td className={`${td} text-right font-medium text-positive tabular-nums`}>+{formatMoney(item.saving)}</td>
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

// ---------- Spending persona ----------

export function PersonaDetail({ persona }) {
  if (persona?.status !== 'ok') return null
  return (
    <div className="space-y-8">
      <div>
        <p className="font-serif text-4xl text-fg">{persona.persona}</p>
        <p className="mt-1 text-fg-muted">{persona.description}</p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-line">
            <tr>
              <th className={th}>Trait</th>
              <th className={`${th} text-right`}>You</th>
              <th className={`${th} text-right`}>Typical {persona.persona}</th>
            </tr>
          </thead>
          <tbody>
            {persona.traits.map((trait) => (
              <tr key={trait.label} className="border-b border-line/60">
                <td className={`${td} text-fg`}>{trait.label}</td>
                <td className={`${td} text-right font-medium text-fg tabular-nums`}>{trait.you}</td>
                <td className={`${td} text-right text-fg-muted tabular-nums`}>{trait.typical}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
