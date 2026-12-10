import { CategoryIcon } from './CategoryBadge'
import ExpectedMenu from './ExpectedMenu'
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
        <EmptyChart>Needs one full month of expenses.</EmptyChart>
      ) : (
        <div className="space-y-2">
          <p className="font-serif text-4xl text-fg tabular-nums">{formatMoney(forecast.predicted)}</p>
          {change && (
            <p className={`text-sm ${change.amount > 0 ? 'text-negative' : 'text-positive'}`}>
              {change.amount > 0 ? '▲' : '▼'} {formatMoney(Math.abs(change.amount))} (
              {Math.abs(change.percent).toFixed(0)}%) on last month
            </p>
          )}
          {forecast.interval_80 && (
            <p className="text-sm text-fg-muted">
              80% likely between {formatMoney(forecast.interval_80.lower)} and{' '}
              {formatMoney(forecast.interval_80.upper)}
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

export function AnomalyItem({ item, onExpected }) {
  return (
    <li className="category-hover flex items-start justify-between gap-3 py-2.5 text-sm">
      <CategoryIcon name={item.expense.category.name} size="sm" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-fg">
          {item.expense.note || item.expense.category.name}
        </span>
        <span className="block text-xs text-fg-subtle">
          {formatDate(item.expense.expense_date)} · {item.expense.category.name} · usually{' '}
          {formatMoney(item.typical)}
        </span>
        <span className="block truncate text-xs text-fg-subtle">{item.reason}</span>
      </span>
      <span className="flex shrink-0 flex-col items-end gap-1 text-right">
        <span className="block font-medium text-fg tabular-nums">{formatMoney(item.expense.amount)}</span>
        <span className="block text-xs text-warning">{item.ratio}× usual</span>
        {onExpected && <ExpectedMenu expense={item.expense} onMark={onExpected} compact />}
      </span>
    </li>
  )
}

export function AnomaliesCard({ anomalies, onExpand, onExpected }) {
  const shown = anomalies.slice(0, 3)
  return (
    <ChartCard title="Unusual expenses" subtitle="Unplanned spending well above your usual" onExpand={onExpand}>
      {shown.length === 0 ? (
        <EmptyChart>Nothing unusual right now.</EmptyChart>
      ) : (
        <>
          <ul className="divide-y divide-line">
            {shown.map((item) => (
              <AnomalyItem key={item.expense.id} item={item} onExpected={onExpected} />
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

export function PersonaCard({ persona, onExpand }) {
  if (!persona) return null
  const ready = persona.status === 'ok'
  return (
    <ChartCard title="Spending persona" onExpand={ready ? onExpand : undefined}>
      {ready ? (
        <div className="space-y-2">
          <p className="font-serif text-3xl text-fg">{persona.persona}</p>
          <p className="text-sm text-fg-muted">{persona.description}</p>
          <p className="text-xs text-fg-subtle">
            {persona.traits[0].label}: you {persona.traits[0].you}, typical {persona.traits[0].typical}
          </p>
        </div>
      ) : (
        <EmptyChart>{persona.message}</EmptyChart>
      )}
    </ChartCard>
  )
}
