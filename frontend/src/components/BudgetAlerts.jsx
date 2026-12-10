import { categoryEmoji } from '../config/categories'
import { formatMoney } from '../utils/format'

// Banner listing budgets that are over (or close to) their limit this month.
export default function BudgetAlerts({ report, onManage }) {
  const over = report?.budgets.filter((b) => b.status === 'over') ?? []
  const warning = report?.budgets.filter((b) => b.status === 'warning') ?? []
  if (over.length === 0 && warning.length === 0) return null

  return (
    <div className="space-y-2" role="status">
      {over.length > 0 && (
        <div className="flex items-start gap-3 rounded-2xl border border-negative/30 bg-surface px-4 py-3 text-negative">
          <span aria-hidden="true" className="text-lg leading-6">⛔</span>
          <div className="flex-1 text-sm">
            <p className="font-semibold">Over budget this month</p>
            <p>
              {over
                .map((b) => `${[categoryEmoji(b.category), b.category].filter(Boolean).join(' ')}: ${formatMoney(b.spent)} of ${formatMoney(b.limit)}`)
                .join(' · ')}
            </p>
          </div>
          {onManage && (
            <button type="button" onClick={onManage} className="text-sm font-medium underline">
              Budgets
            </button>
          )}
        </div>
      )}
      {warning.length > 0 && (
        <div className="flex items-start gap-3 rounded-2xl border border-warning/30 bg-surface px-4 py-3 text-warning">
          <span aria-hidden="true" className="text-lg leading-6">⚠️</span>
          <div className="flex-1 text-sm">
            <p className="font-semibold">Close to budget</p>
            <p>
              {warning
                .map((b) => `${[categoryEmoji(b.category), b.category].filter(Boolean).join(' ')}: ${b.percentage.toFixed(0)}% used (${formatMoney(b.remaining)} left)`)
                .join(' · ')}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
