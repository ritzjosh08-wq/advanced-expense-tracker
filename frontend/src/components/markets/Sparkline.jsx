// A tiny trend line; colour by whether the period ended up or down.
export default function Sparkline({ points, width = 96, height = 28, label }) {
  if (!points || points.length < 2) {
    return <span className="inline-block text-xs text-fg-subtle" style={{ width }} aria-hidden="true" />
  }
  const values = points.map((p) => Number(p.close))
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1
  const path = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width
      const y = height - 2 - ((v - min) / span) * (height - 4)
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
  const up = values.at(-1) >= values[0]

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={label ?? `${up ? 'Up' : 'Down'} over the period`}
      className={up ? 'text-positive' : 'text-negative'}
    >
      <path d={path} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}
