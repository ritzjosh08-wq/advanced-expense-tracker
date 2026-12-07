export default function ChartCard({ title, subtitle, children }) {
  return (
    <section className="rounded-2xl bg-white p-5 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
      {subtitle && <p className="text-sm text-slate-500">{subtitle}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

export function EmptyChart() {
  return <p className="py-8 text-center text-sm text-slate-500">No data for these filters.</p>
}

// Small tooltip shown on hover / keyboard focus of a chart mark.
export function Tooltip({ children, className = '' }) {
  return (
    <div
      role="tooltip"
      className={`pointer-events-none absolute z-10 hidden rounded-lg bg-slate-900 px-3 py-2 text-xs whitespace-nowrap text-white shadow-lg group-hover:block group-focus:block ${className}`}
    >
      {children}
    </div>
  )
}
