import { forecastChange, METHOD_TEXT } from '../utils/insights'
import { formatDate, formatMoney, formatMonth } from '../utils/format'
import ChartCard, { EmptyChart } from './ChartCard'

export function ForecastCard({ forecast, onExpand }) {
  if (!forecast) return null
  const change = forecastChange(forecast)

  return (
    <ChartCard
      title="Next month forecast"
      subtitle={formatMonth(forecast.month, { long: true })}
      onExpand={onExpand}
    >
      {forecast.predicted == null ? (
        <EmptyChart>Add at least one full month of expenses to get a forecast.</EmptyChart>
      ) : (
        <div className="space-y-2">
          <p className="font-serif text-4xl text-fg tabular-nums">{formatMoney(forecast.predicted)}</p>
          {change && (
            <p className={`text-sm ${change.amount > 0 ? 'text-red-300' : 'text-emerald-300'}`}>
              {change.amount > 0 ? '▲' : '▼'} {formatMoney(Math.abs(change.amount))} (
              {Math.abs(change.percent).toFixed(0)}%) on last month
            </p>
          )}
          <p className="text-sm text-fg-subtle">{METHOD_TEXT[forecast.method](forecast.based_on_months)}.</p>
          <p className="text-sm text-fg-subtle">
            {formatMoney(forecast.current_month_spent)} spent so far in{' '}
            {formatMonth(forecast.current_month, { long: true })}.
          </p>
        </div>
      )}
    </ChartCard>
  )
}

export function AnomalyItem({ item }) {
  return (
    <li className="flex items-baseline justify-between gap-4 py-2.5 text-sm">
      <span className="min-w-0">
        <span className="block truncate text-fg">
          {item.expense.note || item.expense.category.name}
        </span>
        <span className="block text-xs text-fg-subtle">
          {formatDate(item.expense.expense_date)} · {item.expense.category.name} · usually{' '}
          {formatMoney(item.typical)}
        </span>
      </span>
      <span className="shrink-0 text-right">
        <span className="block font-medium text-fg tabular-nums">{formatMoney(item.expense.amount)}</span>
        <span className="block text-xs text-amber-300">{item.ratio}× usual</span>
      </span>
    </li>
  )
}

export function AnomaliesCard({ anomalies, onExpand }) {
  const shown = anomalies.slice(0, 3)
  return (
    <ChartCard title="Unusual expenses" subtitle="Much larger than usual for their category" onExpand={onExpand}>
      {shown.length === 0 ? (
        <EmptyChart>Nothing unusual right now.</EmptyChart>
      ) : (
        <>
          <ul className="divide-y divide-line">
            {shown.map((item) => (
              <AnomalyItem key={item.expense.id} item={item} />
            ))}
          </ul>
          {anomalies.length > shown.length && (
            <p className="mt-2 text-xs text-fg-subtle">and {anomalies.length - shown.length} more</p>
          )}
        </>
      )}
    </ChartCard>
  )
}
