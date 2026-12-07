import { formatDate, formatMoney } from '../utils/format'

export default function ExpenseList({ expenses, filtered = false, onEdit, onDelete }) {
  if (expenses.length === 0) {
    return (
      <div className="rounded-2xl bg-white p-8 text-center text-slate-500 shadow-sm">
        {filtered ? 'No expenses match these filters.' : 'No expenses yet. Add your first one above.'}
      </div>
    )
  }

  return (
    <div className="overflow-x-auto rounded-2xl bg-white shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-slate-500">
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
            <tr key={expense.id} className="border-b border-slate-100 last:border-0">
              <td className="px-5 py-3 text-slate-600">{formatDate(expense.expense_date)}</td>
              <td className="px-5 py-3">
                <span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-medium text-slate-700">
                  {expense.category.name}
                </span>
              </td>
              <td className="px-5 py-3 text-slate-600">{expense.note}</td>
              <td className="px-5 py-3 text-right font-medium text-slate-900">
                {formatMoney(expense.amount)}
              </td>
              <td className="px-5 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  onClick={() => onEdit(expense)}
                  className="mr-3 text-slate-600 hover:text-slate-900"
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => onDelete(expense)}
                  className="text-red-600 hover:text-red-800"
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