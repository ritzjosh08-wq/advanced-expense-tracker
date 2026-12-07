import { formatMoney } from '../utils/format'

export default function SummaryCards({ summary, filtered = false }) {
  const cards = [
    { label: filtered ? 'Total spent (filtered)' : 'Total spent', value: formatMoney(summary?.total ?? 0) },
    { label: 'Expenses', value: summary?.count ?? 0 },
    { label: 'Average', value: formatMoney(summary?.average ?? 0) },
  ]

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {cards.map((card) => (
        <div key={card.label} className="rounded-2xl bg-surface p-5 border border-line">
          <p className="text-sm text-fg-subtle">{card.label}</p>
          <p className="mt-1 text-2xl font-semibold text-fg">{card.value}</p>
        </div>
      ))}
    </div>
  )
}