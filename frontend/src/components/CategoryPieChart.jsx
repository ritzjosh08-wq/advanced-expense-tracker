import { CategoryIcon } from './CategoryBadge'
import { useId, useState } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer } from 'recharts'
import { buildSlices } from '../utils/chartData'
import { formatMoney } from '../utils/format'
import { useReducedMotion } from '../utils/useReducedMotion'
import ChartCard, { EmptyChart } from './ChartCard'

const GAP_COLOR = 'var(--surface)' // 2px surface-coloured gap between slices

// The donut itself. `active` / `onActive` link it to a legend or table.
export function Donut({ slices, active, onActive, className = 'w-44', label = 'Pie chart of spending by category', total: knownTotal }) {
  const id = useId().replace(/:/g, '')
  const reducedMotion = useReducedMotion()
  const total = knownTotal ?? slices.reduce((sum, s) => sum + s.total, 0)
  const focused = active === null ? null : slices[active]

  return (
    <div className={`relative aspect-square shrink-0 ${className}`} role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <defs>
            {slices.map((slice, index) => (
              <linearGradient key={slice.category} id={`${id}-slice-${index}`} x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor={slice.color} stopOpacity={1} />
                <stop offset="100%" stopColor={slice.color} stopOpacity={0.72} />
              </linearGradient>
            ))}
            <filter id={`${id}-glow`} x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="4" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          <Pie
            data={slices}
            dataKey="total"
            nameKey="category"
            innerRadius="64%"
            outerRadius="96%"
            startAngle={90}
            endAngle={-270}
            cornerRadius={4}
            stroke={GAP_COLOR}
            strokeWidth={2}
            isAnimationActive={!reducedMotion}
            animationDuration={700}
            onMouseEnter={(_, index) => onActive(index)}
            onMouseLeave={() => onActive(null)}
          >
            {slices.map((slice, index) => (
              <Cell
                key={slice.category}
                fill={`url(#${id}-slice-${index})`}
                opacity={active === null || active === index ? 1 : 0.3}
                filter={active === index ? `url(#${id}-glow)` : undefined}
                className="transition-opacity"
              />
            ))}
          </Pie>
        </PieChart>
      </ResponsiveContainer>

      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
        {focused && <CategoryIcon name={focused.category} size="xs" color={focused.color} className="mb-1" />}
        <span className="max-w-[60%] truncate text-[11px] text-fg-subtle">{focused ? focused.category : 'Total'}</span>
        <span className="font-serif text-lg text-fg tabular-nums">{formatMoney(focused ? focused.total : total)}</span>
        {focused && <span className="text-[11px] text-fg-subtle">{focused.share.toFixed(1)}% of total</span>}
      </div>
    </div>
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
          <Donut slices={slices} active={active} onActive={setActive} className="w-48" />
          <ul className="w-full space-y-1 text-sm" aria-label="Category totals">
            {slices.map((slice, index) => (
              <li
                key={slice.category}
                onMouseEnter={() => setActive(index)}
                onMouseLeave={() => setActive(null)}
                className={`category-hover flex items-center gap-2 rounded-md px-2 py-1 ${active === index ? 'bg-surface-2' : ''}`}
              >
                <CategoryIcon name={slice.category} size="xs" color={slice.color} />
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
