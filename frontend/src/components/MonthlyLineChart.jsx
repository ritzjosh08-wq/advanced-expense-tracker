import { useId } from 'react'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { fillMonths, niceMax } from '../utils/chartData'
import { formatMoney, formatMonth } from '../utils/format'
import { useReducedMotion } from '../utils/useReducedMotion'
import ChartCard, { EmptyChart } from './ChartCard'

const LINE_COLOR = 'var(--accent)'
const PROJECTION_COLOR = 'var(--fg-muted)'
const SURFACE = 'var(--surface)'
const GRID = 'var(--grid)'
const TICK = { fill: 'var(--fg-subtle)', fontSize: 11 }

function axisMoney(value) {
  return formatMoney(value).replace(/\.00$/, '')
}

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  const value = row.projected ? row.forecast : row.total
  return (
    <div className="rounded-lg border border-line-strong bg-surface-2/95 px-3 py-2 text-xs text-fg shadow-xl shadow-black/40">
      <strong>{formatMonth(row.month, { long: true })}</strong>
      {row.projected && ' (forecast)'}
      <br />
      {formatMoney(value)}
      {!row.projected && ` · ${row.count} ${row.count === 1 ? 'expense' : 'expenses'}`}
      {row.projected && row.interval80 && (
        <>
          <br />
          <span className="text-fg-subtle">
            80% likely: {formatMoney(row.interval80[0])} to {formatMoney(row.interval80[1])}
          </span>
        </>
      )}
    </div>
  )
}

// Monthly totals as a glowing line over a gradient area. `projection` ({month, total})
// is drawn as a dashed gold segment from the last month, for forecasts. Its optional
// `interval80` / `interval95` ({lower, upper}) fan out from the last month as shaded bands.
export function LineChart({ months, projection, height = 220 }) {
  const id = useId().replace(/:/g, '')
  const reducedMotion = useReducedMotion()

  const rows = months.map((row, i) => ({
    ...row,
    total: Number(row.total),
    // The forecast line starts at the last real month so the two lines join.
    forecast: projection && i === months.length - 1 ? Number(row.total) : undefined,
  }))
  const bands = projection ? ['interval95', 'interval80'].filter((key) => projection[key]) : []
  if (projection) {
    const last = rows.at(-1)
    for (const key of bands) {
      if (last) last[key] = [last.total, last.total]
    }
    rows.push({
      month: projection.month,
      total: undefined,
      forecast: Number(projection.total),
      projected: true,
      count: 0,
      ...Object.fromEntries(
        bands.map((key) => [key, [Number(projection[key].lower), Number(projection[key].upper)]]),
      ),
    })
  }
  const yMax = niceMax(
    Math.max(0, ...rows.map((row) => Math.max(row.total ?? 0, row.forecast ?? 0, row.interval95?.[1] ?? 0))),
  )

  return (
    <div>
      <div style={{ height }} role="img" aria-label="Line chart of total spending per month">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 12, right: 24, bottom: 0, left: 4 }}>
            <defs>
              <linearGradient id={`${id}-area`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={LINE_COLOR} stopOpacity={0.45} />
                <stop offset="100%" stopColor={LINE_COLOR} stopOpacity={0} />
              </linearGradient>
              <filter id={`${id}-glow`} x="-10%" y="-30%" width="120%" height="160%">
                <feGaussianBlur stdDeviation="3.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 4" />
            <XAxis
              dataKey="month"
              tickFormatter={(month) => formatMonth(month)}
              tick={TICK}
              tickLine={false}
              axisLine={{ stroke: 'rgb(255 255 255 / 0.18)' }}
              // Every month in the large chart; every other month in the small card.
              interval={height >= 300 || rows.length <= 6 ? 0 : 1}
            />
            <YAxis
              domain={[0, yMax]}
              ticks={[0, yMax / 2, yMax]}
              tickFormatter={axisMoney}
              tick={TICK}
              tickLine={false}
              axisLine={false}
              width={58}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ stroke: 'var(--fg-subtle)', strokeWidth: 1 }} />
            <Area
              type="monotone"
              dataKey="total"
              stroke="none"
              fill={`url(#${id}-area)`}
              isAnimationActive={!reducedMotion}
              activeDot={false}
            />
            <Line
              type="monotone"
              dataKey="total"
              stroke={LINE_COLOR}
              strokeWidth={2}
              filter={`url(#${id}-glow)`}
              dot={{ r: 4, fill: LINE_COLOR, stroke: SURFACE, strokeWidth: 2 }}
              activeDot={{ r: 6, fill: LINE_COLOR, stroke: SURFACE, strokeWidth: 2 }}
              connectNulls={false}
              isAnimationActive={!reducedMotion}
            />
            {bands.map((key) => (
              <Area
                key={key}
                type="linear"
                dataKey={key}
                stroke="none"
                fill={PROJECTION_COLOR}
                fillOpacity={key === 'interval80' ? 0.22 : 0.1}
                activeDot={false}
                isAnimationActive={!reducedMotion}
              />
            ))}
            {projection && (
              <Line
                type="linear"
                dataKey="forecast"
                stroke={PROJECTION_COLOR}
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={(props) =>
                  props.payload.projected ? (
                    <circle key="forecast-dot" cx={props.cx} cy={props.cy} r={5} fill={SURFACE} stroke={PROJECTION_COLOR} strokeWidth={2} />
                  ) : (
                    <g key={`no-dot-${props.index}`} />
                  )
                }
                activeDot={false}
                isAnimationActive={!reducedMotion}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <table className="sr-only">
        <caption>Monthly spending</caption>
        <tbody>
          {rows.map((row) => (
            <tr key={row.month}>
              <th>
                {formatMonth(row.month, { long: true })}
                {row.projected && ' (forecast)'}
              </th>
              <td>
                {formatMoney(row.projected ? row.forecast : row.total)}
                {row.projected &&
                  row.interval80 &&
                  ` (80% interval ${formatMoney(row.interval80[0])} to ${formatMoney(row.interval80[1])})`}
              </td>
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
