import { useState } from 'react'
import { buildSlices } from '../utils/chartData'
import { formatMoney } from '../utils/format'
import ChartCard, { EmptyChart } from './ChartCard'

const SIZE = 220
const CENTER = SIZE / 2
const OUTER = 104
const INNER = 66

function point(radius, angle) {
  return [CENTER + radius * Math.sin(angle), CENTER - radius * Math.cos(angle)]
}

function arcPath(start, end) {
  const large = end - start > Math.PI ? 1 : 0
  const [x1, y1] = point(OUTER, start)
  const [x2, y2] = point(OUTER, end)
  const [x3, y3] = point(INNER, end)
  const [x4, y4] = point(INNER, start)
  return [
    `M ${x1} ${y1}`,
    `A ${OUTER} ${OUTER} 0 ${large} 1 ${x2} ${y2}`,
    `L ${x3} ${y3}`,
    `A ${INNER} ${INNER} 0 ${large} 0 ${x4} ${y4}`,
    'Z',
  ].join(' ')
}

// The donut itself. `active` / `onActive` link it to a legend or table.
export function Donut({ slices, active, onActive, className = 'w-44' }) {
  const total = slices.reduce((sum, s) => sum + s.total, 0)
  const focused = active === null ? null : slices[active]
  const arcs = slices.reduce((acc, slice) => {
    const start = acc.at(-1)?.end ?? 0
    return [...acc, { ...slice, start, end: start + (slice.share / 100) * Math.PI * 2 }]
  }, [])

  return (
    <svg
      viewBox={`0 0 ${SIZE} ${SIZE}`}
      className={`shrink-0 ${className}`}
      role="img"
      aria-label="Pie chart of spending by category"
    >
      {arcs.length === 1 ? (
        <circle
          cx={CENTER}
          cy={CENTER}
          r={(OUTER + INNER) / 2}
          fill="none"
          stroke={arcs[0].color}
          strokeWidth={OUTER - INNER}
          onMouseEnter={() => onActive(0)}
          onMouseLeave={() => onActive(null)}
        />
      ) : (
        arcs.map((arc, index) => (
          <path
            key={arc.category}
            d={arcPath(arc.start, arc.end)}
            fill={arc.color}
            stroke="#0f1729"
            strokeWidth={2}
            strokeLinejoin="round"
            opacity={active === null || active === index ? 1 : 0.3}
            className="transition-opacity"
            onMouseEnter={() => onActive(index)}
            onMouseLeave={() => onActive(null)}
          />
        ))
      )}
      <text x={CENTER} y={CENTER - 8} textAnchor="middle" className="fill-fg-subtle text-[11px]">
        {focused ? focused.category : 'Total'}
      </text>
      <text x={CENTER} y={CENTER + 13} textAnchor="middle" className="fill-fg font-serif text-[18px]">
        {formatMoney(focused ? focused.total : total)}
      </text>
      {focused && (
        <text x={CENTER} y={CENTER + 30} textAnchor="middle" className="fill-fg-subtle text-[11px]">
          {focused.share.toFixed(1)}% of total
        </text>
      )}
    </svg>
  )
}

export function Swatch({ color }) {
  return <span className="h-3 w-3 shrink-0 rounded-sm" style={{ backgroundColor: color }} aria-hidden="true" />
}

export default function CategoryPieChart({ data, colors, onExpand }) {
  const [active, setActive] = useState(null)
  const slices = buildSlices(data, colors)

  return (
    <ChartCard title="Spending by category" subtitle="Share of the filtered total" onExpand={onExpand}>
      {slices.length === 0 ? (
        <EmptyChart />
      ) : (
        <div className="flex flex-col items-center gap-4">
          <Donut slices={slices} active={active} onActive={setActive} />
          <ul className="w-full space-y-1 text-sm" aria-label="Category totals">
            {slices.map((slice, index) => (
              <li
                key={slice.category}
                onMouseEnter={() => setActive(index)}
                onMouseLeave={() => setActive(null)}
                className={`flex items-center gap-2 rounded-md px-2 py-1 ${active === index ? 'bg-surface-2' : ''}`}
              >
                <Swatch color={slice.color} />
                <span className="flex-1 truncate text-fg-muted">{slice.category}</span>
                <span className="w-10 shrink-0 text-right text-fg-subtle tabular-nums">
                  {slice.share.toFixed(0)}%
                </span>
                <span className="shrink-0 text-right font-medium text-fg tabular-nums">
                  {formatMoney(slice.total)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </ChartCard>
  )
}
