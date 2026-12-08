import { formatMoney } from '../utils/format'

// Banner listing budgets that are over (or close to) their limit this month.
export default function BudgetAlerts({ report, onManage }) {
  const over = report?.budgets.filter((b) => b.status === 'over') ?? []
  const warning = report?.budgets.filter((b) => b.status === 'warning') ?? []
  if (over.length === 0 && warning.length === 0) return null

  return (
    <div className="space-y-2" role="status">
      {over.length > 0 && (
        <div className="flex items-start gap-3 rounded-2xl border border-red-500/30 bg-[#2a0f2c]/85 px-4 py-3 backdrop-blur-xl text-red-300">
          <span aria-hidden="true" className="text-lg leading-6">⛔</span>
          <div className="flex-1 text-sm">
            <p className="font-semibold">Over budget this month</p>
            <p>
              {over
                .map((b) => `${b.category}: ${formatMoney(b.spent)} of ${formatMoney(b.limit)}`)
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
        <div className="flex items-start gap-3 rounded-2xl border border-amber-500/30 bg-[#2a1f12]/85 px-4 py-3 backdrop-blur-xl text-amber-200">
          <span aria-hidden="true" className="text-lg leading-6">⚠️</span>
          <div className="flex-1 text-sm">
            <p className="font-semibold">Close to budget</p>
            <p>
              {warning
                .map((b) => `${b.category}: ${b.percentage.toFixed(0)}% used (${formatMoney(b.remaining)} left)`)
                .join(' · ')}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
