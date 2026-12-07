import { formatMoney, formatMonth } from '../utils/format'
import ChartCard, { EmptyChart, Tooltip } from './ChartCard'

const MONTHS_SHOWN = 12
const CHART_HEIGHT = 160 // px

// Fill gaps so months with no spending still show as an empty slot.
function fillMonths(rows) {
  if (rows.length === 0) return []
  const byMonth = new Map(rows.map((row) => [row.month, row]))
  const [startYear, startMonth] = rows[0].month.split('-').map(Number)
  const [endYear, endMonth] = rows.at(-1).month.split('-').map(Number)

  const filled = []
  for (let y = startYear, m = startMonth; y < endYear || (y === endYear && m <= endMonth); ) {
    const key = `${y}-${String(m).padStart(2, '0')}`
    filled.push(byMonth.get(key) ?? { month: key, total: 0, count: 0 })
    m += 1
    if (m > 12) {
      m = 1
      y += 1
    }
  }
  return filled.slice(-MONTHS_SHOWN)
}

export default function MonthlyChart({ data }) {
  const months = fillMonths(data)
  const max = Math.max(...months.map((row) => Number(row.total)), 0)
  const peak = months.find((row) => Number(row.total) === max)

  return (
    <ChartCard
      title="Monthly spending"
      subtitle={
        peak && max > 0
          ? `Highest: ${formatMonth(peak.month, { long: true })} · ${formatMoney(max)}`
          : `Last ${MONTHS_SHOWN} months`
      }
    >
      {months.length === 0 ? (
        <EmptyChart />
      ) : (
        <div>
          <div
            className="flex items-end gap-0.5 border-b border-slate-200"
            style={{ height: CHART_HEIGHT }}
          >
            {months.map((row) => {
              const total = Number(row.total)
              const height = max ? Math.max((total / max) * CHART_HEIGHT, total > 0 ? 2 : 0) : 0
              return (
                <div
                  key={row.month}
                  tabIndex={0}
                  aria-label={`${formatMonth(row.month, { long: true })}: ${formatMoney(total)}, ${row.count} expenses`}
                  className="group relative flex h-full flex-1 items-end justify-center rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
                >
                  <div
                    className="w-full max-w-10 rounded-t bg-indigo-500 group-hover:bg-indigo-600"
                    style={{ height }}
                  />
                  <Tooltip className="bottom-full left-1/2 mb-1 -translate-x-1/2">
                    <strong>{formatMonth(row.month, { long: true })}</strong>
                    <br />
                    {formatMoney(total)} · {row.count} {row.count === 1 ? 'expense' : 'expenses'}
                  </Tooltip>
                </div>
              )
            })}
          </div>
          <div className="mt-2 flex gap-0.5">
            {months.map((row) => (
              <span key={row.month} className="flex-1 truncate text-center text-xs text-slate-500">
                {formatMonth(row.month)}
              </span>
            ))}
          </div>
        </div>
      )}
    </ChartCard>
  )
}
