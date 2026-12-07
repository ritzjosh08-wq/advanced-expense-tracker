// A panel on the Overview. With onExpand, clicking anywhere on it (or its
// "View details" button) opens the larger detail view.
export default function ChartCard({ title, subtitle, children, onExpand, className = '' }) {
  return (
    <section
      onClick={onExpand}
      className={`group/card relative rounded-2xl border border-line bg-surface/90 p-5 transition-colors ${
        onExpand ? 'cursor-pointer hover:border-accent/50 hover:bg-surface' : ''
      } ${className}`}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-fg">{title}</h2>
          {subtitle && <p className="text-sm text-fg-subtle">{subtitle}</p>}
        </div>
        {onExpand && (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              onExpand()
            }}
            className="shrink-0 rounded-lg border border-line-strong px-2.5 py-1 text-xs font-medium text-fg-muted group-hover/card:border-accent/60 group-hover/card:text-accent hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-accent/50 focus-visible:outline-none"
          >
            View details
          </button>
        )}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  )
}

export function EmptyChart({ children = 'No data for these filters.' }) {
  return <p className="py-8 text-center text-sm text-fg-subtle">{children}</p>
}

// Small tooltip shown on hover / keyboard focus of a chart mark.
export function Tooltip({ children, className = '' }) {
  return (
    <div
      role="tooltip"
      className={`pointer-events-none absolute z-10 hidden rounded-lg border border-line-strong bg-surface-2 px-3 py-2 text-xs whitespace-nowrap text-fg shadow-xl shadow-black/40 group-hover:block group-focus:block ${className}`}
    >
      {children}
    </div>
  )
}
