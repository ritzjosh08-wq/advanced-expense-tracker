import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../AuthContext'
import ExpenseFilters from '../components/ExpenseFilters'
import ExpenseForm from '../components/ExpenseForm'
import ExpenseList from '../components/ExpenseList'
import SummaryCards from '../components/SummaryCards'

const EMPTY_FILTERS = { category: '', start_date: '', end_date: '' }

export default function DashboardPage() {
  const { token, user, logout } = useAuth()

  const [expenses, setExpenses] = useState([])
  const [summary, setSummary] = useState(null)
  const [categories, setCategories] = useState([])
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [editing, setEditing] = useState(null)
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    try {
      const [expenseList, stats, categoryList] = await Promise.all([
        api.listExpenses(token, filters),
        api.getSummary(token),
        api.listCategories(),
      ])
      setExpenses(expenseList)
      setSummary(stats)
      setCategories(categoryList)
      setError('')
    } catch (err) {
      if (err.status === 401) logout()
      else setError(err.message)
    }
  }, [token, filters, logout])

  useEffect(() => {
    loadData()
  }, [loadData])

  async function handleSave(expense) {
    if (editing) {
      await api.updateExpense(token, editing.id, expense)
      setEditing(null)
    } else {
      await api.createExpense(token, expense)
    }
    await loadData()
  }

  async function handleDelete(expense) {
    if (!window.confirm(`Delete "${expense.note || expense.category.name}"?`)) return
    await api.deleteExpense(token, expense.id)
    if (editing?.id === expense.id) setEditing(null)
    await loadData()
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="flex items-center justify-between bg-white px-6 py-4 shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">Expense Tracker</h1>
        <div className="flex items-center gap-4">
          <span className="text-sm text-slate-600">{user?.email}</span>
          <button
            onClick={logout}
            className="rounded-lg border border-slate-300 px-3 py-1 text-sm hover:bg-slate-50"
          >
            Log out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 p-6">
        {error && <p className="rounded-lg bg-red-50 px-4 py-3 text-red-700">{error}</p>}

        <SummaryCards summary={summary} />

        <ExpenseForm
          key={editing?.id ?? 'new'}
          initial={editing}
          categories={categories}
          onSave={handleSave}
          onCancel={() => setEditing(null)}
        />

        <ExpenseFilters filters={filters} categories={categories} onChange={setFilters} />

        <ExpenseList expenses={expenses} onEdit={setEditing} onDelete={handleDelete} />
      </main>
    </div>
  )
}