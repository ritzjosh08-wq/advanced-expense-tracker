import { formatMoney } from '../utils/format'
import ChartCard, { EmptyChart, Tooltip } from './ChartCard'

const MAX_ROWS = 8

// Spending per category as horizontal bars, largest first. Categories past the
// eighth are folded into "Other" so the chart stays readable.
function foldRows(rows) {
  if (rows.length <= MAX_ROWS) return rows
  const top = rows.slice(0, MAX_ROWS - 1)
  const rest = rows.slice(MAX_ROWS - 1)
  return [
    ...top,
    {
      category: `Other (${rest.length})`,
      total: rest.reduce((sum, row) => sum + Number(row.total), 0),
      count: rest.reduce((sum, row) => sum + row.count, 0),
      percentage: Math.round(rest.reduce((sum, row) => sum + row.percentage, 0) * 10) / 10,
    },
  ]
}

export default function CategoryChart({ data }) {
  const rows = foldRows(data)
  const max = Math.max(...rows.map((row) => Number(row.total)), 0)

  return (
    <ChartCard title="Spending by category" subtitle="Share of the filtered total">
      {rows.length === 0 ? (
        <EmptyChart />
      ) : (
        <ul className="space-y-3">
          {rows.map((row) => (
            <li
              key={row.category}
              tabIndex={0}
              aria-label={`${row.category}: ${formatMoney(row.total)}, ${row.percentage}% of total, ${row.count} expenses`}
              className="group relative grid grid-cols-[7rem_1fr_auto] items-center gap-3 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
            >
              <span className="truncate text-sm text-slate-700">{row.category}</span>
              <div className="h-3 rounded-r bg-slate-100">
                <div
                  className="h-3 rounded-r bg-indigo-500 transition-[width] group-hover:bg-indigo-600"
                  style={{ width: `${max ? (Number(row.total) / max) * 100 : 0}%` }}
                />
              </div>
              <span className="w-24 text-right text-sm font-medium text-slate-900 tabular-nums">
                {formatMoney(row.total)}
              </span>
              <Tooltip className="bottom-full left-28 mb-1">
                <strong>{row.category}</strong> · {row.percentage}% of total · {row.count}{' '}
                {row.count === 1 ? 'expense' : 'expenses'}
              </Tooltip>
            </li>
          ))}
        </ul>
      )}
    </ChartCard>
  )
}
