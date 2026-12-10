import CategoryBadge from './CategoryBadge'
import ExpectedMenu, { ExpectedTag } from './ExpectedMenu'
import { formatDate, formatMoney, getDisplayCurrency } from '../utils/format'

export default function ExpenseList({ expenses, filtered = false, onEdit, onDelete, onExpected, onUnexpected }) {
  if (expenses.length === 0) {
    return (
      <div className="glass rounded-2xl p-8 text-center text-fg-subtle">
        {filtered ? 'No expenses match these filters.' : 'No expenses yet. Add your first one above.'}
      </div>
    )
  }

  return (
    <div className="glass overflow-x-auto rounded-2xl">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-fg-subtle">
          <tr>
            <th className="px-5 py-3 font-medium">Date</th>
            <th className="px-5 py-3 font-medium">Category</th>
            <th className="px-5 py-3 font-medium">Note</th>
            <th className="px-5 py-3 text-right font-medium">Amount</th>
            <th className="px-5 py-3"></th>
          </tr>
        </thead>
        <tbody>
          {expenses.map((expense) => (
            <tr key={expense.id} className="border-b border-line last:border-0">
              <td className="px-5 py-3 text-fg-muted">{formatDate(expense.expense_date)}</td>
              <td className="px-5 py-3">
                <CategoryBadge name={expense.category.name} className="text-sm" />
              </td>
              <td className="px-5 py-3 text-fg-muted">
                {expense.note}
                {expense.expected && (
                  <span className={expense.note ? 'mt-1 block' : 'block'}>
                    <ExpectedTag expense={expense} />
                  </span>
                )}
              </td>
              <td className="px-5 py-3 text-right font-medium text-fg">
                {formatMoney(expense.amount)}
                {expense.currency !== getDisplayCurrency() && (
                  <span className="block text-xs font-normal text-fg-subtle">
                    {formatMoney(expense.original_amount, expense.currency)}
                  </span>
                )}
              </td>
              <td className="px-5 py-3 text-right whitespace-nowrap">
                {onExpected &&
                  (expense.expected ? (
                    <button
                      type="button"
                      onClick={() => onUnexpected(expense)}
                      className="mr-3 text-fg-muted hover:text-fg"
                    >
                      Remove expected
                    </button>
                  ) : (
                    <span className="mr-2 inline-block align-middle">
                      <ExpectedMenu expense={expense} onMark={onExpected} compact />
                    </span>
                  ))}
                <button
                  type="button"
                  onClick={() => onEdit(expense)}
                  className="mr-3 text-fg-muted hover:text-fg"
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => onDelete(expense)}
                  className="text-negative hover:text-negative"
                >
                  Delete
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}