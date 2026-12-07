import { useState } from 'react'
import { fillMonths, niceMax } from '../utils/chartData'
import { formatMoney, formatMonth } from '../utils/format'
import ChartCard, { EmptyChart } from './ChartCard'

const LINE_COLOR = '#338ced'
const PROJECTION_COLOR = '#d9b26f'

// Line chart of monthly totals. `projection` ({month, total}) is drawn as a dashed
// segment from the last month, for forecasts.
export function LineChart({ months, projection, width = 460, height = 220 }) {
  const [active, setActive] = useState(null)
  const pad = { top: 16, right: 28, bottom: 28, left: 60 }
  const points = projection ? [...months, { ...projection, projected: true }] : months
  const values = points.map((row) => Number(row.total))
  const yMax = niceMax(Math.max(...values, 0))

  const plotW = width - pad.left - pad.right
  const plotH = height - pad.top - pad.bottom
  const step = points.length > 1 ? plotW / (points.length - 1) : 0
  const x = (i) => pad.left + (points.length > 1 ? i * step : plotW / 2)
  const y = (v) => pad.top + plotH - (v / yMax) * plotH
  const ticks = [0, yMax / 2, yMax]
  const labelEvery = Math.ceil(points.length / 12)

  const solid = months.map((row, i) => `${i === 0 ? 'M' : 'L'} ${x(i)} ${y(Number(row.total))}`).join(' ')
  const focused = active === null ? null : points[active]

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full"
        role="img"
        aria-label="Line chart of total spending per month"
        onMouseLeave={() => setActive(null)}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line
              x1={pad.left}
              x2={width - pad.right}
              y1={y(tick)}
              y2={y(tick)}
              stroke="#24314d"
              strokeDasharray={tick === 0 ? undefined : '3 4'}
            />
            <text x={pad.left - 8} y={y(tick) + 4} textAnchor="end" className="fill-fg-subtle text-[11px]">
              {formatMoney(tick).replace(/\.00$/, '')}
            </text>
          </g>
        ))}

        {points.map((row, i) =>
          i % labelEvery === 0 || i === points.length - 1 ? (
            <text
              key={row.month}
              x={x(i)}
              y={height - 8}
              textAnchor="middle"
              className={`text-[11px] ${active === i ? 'fill-fg' : 'fill-fg-subtle'}`}
            >
              {formatMonth(row.month)}
            </text>
          ) : null,
        )}

        {focused && (
          <line x1={x(active)} x2={x(active)} y1={pad.top} y2={pad.top + plotH} stroke="#7c879e" strokeWidth={1} />
        )}

        <path d={solid} fill="none" stroke={LINE_COLOR} strokeWidth={2} strokeLinejoin="round" />
        {projection && months.length > 0 && (
          <path
            d={`M ${x(months.length - 1)} ${y(Number(months.at(-1).total))} L ${x(months.length)} ${y(Number(projection.total))}`}
            fill="none"
            stroke={PROJECTION_COLOR}
            strokeWidth={2}
            strokeDasharray="5 5"
          />
        )}

        {points.map((row, i) => (
          <circle
            key={row.month}
            cx={x(i)}
            cy={y(Number(row.total))}
            r={active === i ? 6 : 4}
            fill={row.projected ? '#0f1729' : LINE_COLOR}
            stroke={row.projected ? PROJECTION_COLOR : '#0f1729'}
            strokeWidth={2}
          />
        ))}

        {/* Wide invisible hit areas: hovering anywhere in a month's column selects it. */}
        {points.map((row, i) => (
          <rect
            key={row.month}
            x={points.length > 1 ? x(i) - step / 2 : pad.left}
            y={pad.top}
            width={points.length > 1 ? step : plotW}
            height={plotH}
            fill="transparent"
            onMouseEnter={() => setActive(i)}
          />
        ))}
      </svg>

      {focused && (
        <div
          role="tooltip"
          className="pointer-events-none absolute top-0 rounded-lg border border-line-strong bg-surface-2 px-3 py-2 text-xs whitespace-nowrap text-fg shadow-xl shadow-black/40"
          style={{
            left: `${(x(active) / width) * 100}%`,
            transform: `translateX(${active > points.length / 2 ? '-105%' : '5%'})`,
          }}
        >
          <strong>{formatMonth(focused.month, { long: true })}</strong>
          {focused.projected && ' (forecast)'}
          <br />
          {formatMoney(focused.total)}
          {!focused.projected && ` · ${focused.count} ${focused.count === 1 ? 'expense' : 'expenses'}`}
        </div>
      )}

      <table className="sr-only">
        <caption>Monthly spending</caption>
        <tbody>
          {points.map((row) => (
            <tr key={row.month}>
              <th>
                {formatMonth(row.month, { long: true })}
                {row.projected && ' (forecast)'}
              </th>
              <td>{formatMoney(row.total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function MonthlyLineChart({ data, onExpand }) {
  const months = fillMonths(data, 12)
  const peak = months.reduce((best, row) => (Number(row.total) > Number(best?.total ?? -1) ? row : best), null)

  return (
    <ChartCard
      title="Monthly spending"
      subtitle={
        peak && Number(peak.total) > 0
          ? `Highest: ${formatMonth(peak.month, { long: true })}, ${formatMoney(peak.total)}`
          : 'Last 12 months'
      }
      onExpand={onExpand}
    >
      {months.length === 0 ? <EmptyChart /> : <LineChart months={months} />}
    </ChartCard>
  )
}
