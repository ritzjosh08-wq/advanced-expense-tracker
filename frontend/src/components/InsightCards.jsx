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
        {item.reasons?.length > 1 && (
          <span className="block truncate text-xs text-fg-subtle">{item.reasons.slice(1).join('. ')}</span>
        )}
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

export function PersonaCard({ persona, onExpand }) {
  if (!persona) return null
  const ready = persona.status === 'ok'
  return (
    <ChartCard title="Your spending persona" subtitle="Who you spend like" onExpand={ready ? onExpand : undefined}>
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

export function ModelReportCard({ report, onExpand }) {
  const main = report?.models?.[0]
  const baseline = report?.models?.find((m) => m.key === 'most_common')
  return (
    <ChartCard
      title="Category predictions"
      subtitle="How often the suggested category is right"
      onExpand={report?.status === 'ok' ? onExpand : undefined}
    >
      {!report ? (
        <EmptyChart>Measuring accuracy…</EmptyChart>
      ) : report.status !== 'ok' ? (
        <EmptyChart>{report.message}</EmptyChart>
      ) : (
        <div className="space-y-2">
          <p className="font-serif text-4xl text-fg tabular-nums">{+(main.accuracy * 100).toFixed(1)}%</p>
          <p className="text-sm text-fg-muted">
            right on {report.examples} of your labelled expenses, each predicted by a model that
            hadn’t seen it
          </p>
          <p className="text-xs text-fg-subtle">
            Guessing your most common category would score {+(baseline.accuracy * 100).toFixed(1)}%.
          </p>
        </div>
      )}
    </ChartCard>
  )
}
