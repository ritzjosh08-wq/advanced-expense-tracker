import { useId } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatPrice } from '../../utils/market'
import { useReducedMotion } from '../../utils/useReducedMotion'

const TICK = { fill: 'var(--fg-subtle)', fontSize: 11 }

function label(time, range, long = false) {
  const date = new Date(time.includes(' ') ? time.replace(' ', 'T') : `${time}T00:00`)
  if (range === '1D') return date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
  if (range === '1W')
    return date.toLocaleString(undefined, long
      ? { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }
      : { weekday: 'short' })
  if (range === '5Y' && !long) return date.toLocaleDateString(undefined, { month: 'short', year: '2-digit' })
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', ...(long || range === '1Y' ? { year: 'numeric' } : {}) })
}

export default function PriceChart({ points, range, currency, height = 240, streaming = false }) {
  const id = useId().replace(/:/g, '')
  const reducedMotion = useReducedMotion()
  const rows = points.map((p) => ({ time: p.time, close: Number(p.close) }))
  const up = rows.length > 1 && rows.at(-1).close >= rows[0].close
  const color = up ? 'var(--positive)' : 'var(--negative)'

  return (
    <div style={{ height }} role="img" aria-label={`Price over ${range}: ${up ? 'up' : 'down'}`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={`${id}-fill`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.22} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis
            dataKey="time"
            tickFormatter={(t) => label(t, range)}
            tick={TICK}
            tickLine={false}
            axisLine={false}
            minTickGap={40}
          />
          <YAxis
            domain={['auto', 'auto']}
            tickFormatter={(v) => formatPrice(v, currency).replace(/\.\d+$/, '')}
            tick={TICK}
            tickLine={false}
            axisLine={false}
            width={64}
          />
          <Tooltip
            cursor={{ stroke: 'var(--line-strong)' }}
            content={({ active, payload }) =>
              active && payload?.length ? (
                <div className="rounded-lg border border-line-strong bg-surface-2/95 px-3 py-2 text-xs text-fg shadow-xl shadow-black/40">
                  <div className="text-fg-subtle">{label(payload[0].payload.time, range, true)}</div>
                  <div className="font-medium tabular-nums">{formatPrice(payload[0].value, currency)}</div>
                </div>
              ) : null
            }
          />
          <Area
            type="monotone"
            dataKey="close"
            stroke={color}
            strokeWidth={2}
            fill={`url(#${id}-fill)`}
            isAnimationActive={!reducedMotion && !streaming}
            animationDuration={500}
            activeDot={{ r: 4, stroke: 'var(--surface)', strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
