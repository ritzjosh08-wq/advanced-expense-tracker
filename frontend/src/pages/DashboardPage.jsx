import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import CategoryChart from '../components/CategoryChart'
import ExpenseFilters from '../components/ExpenseFilters'
import ExpenseForm from '../components/ExpenseForm'
import ExpenseList from '../components/ExpenseList'
import MonthlyChart from '../components/MonthlyChart'
import SummaryCards from '../components/SummaryCards'

const EMPTY_FILTERS = { category: '', start_date: '', end_date: '' }

export default function DashboardPage() {
  const { token, user, logout } = useAuth()

  const [data, setData] = useState({
    expenses: [],
    summary: null,
    byCategory: [],
    monthly: [],
    categories: [],
  })
  const [loading, setLoading] = useState(true)
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [reloadKey, setReloadKey] = useState(0)
  const [editing, setEditing] = useState(null)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)

  const filtersInvalid =
    filters.start_date && filters.end_date && filters.start_date > filters.end_date

  useEffect(() => {
    if (filtersInvalid) return
    let cancelled = false

    Promise.all([
      api.listExpenses(token, filters),
      api.getSummary(token, filters),
      api.getByCategory(token, filters),
      api.getMonthly(token, filters),
      api.listCategories(),
    ])
      .then(([expenses, summary, byCategory, monthly, categories]) => {
        if (cancelled) return
        setData({ expenses, summary, byCategory, monthly, categories })
        setError('')
      })
      .catch((err) => {
        if (cancelled) return
        if (err.status === 401) logout()
        else setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [token, filters, filtersInvalid, reloadKey, logout])

  const reload = () => setReloadKey((key) => key + 1)

  async function handleSave(expense) {
    if (editing) {
      await api.updateExpense(token, editing.id, expense)
      setEditing(null)
    } else {
      await api.createExpense(token, expense)
    }
    reload()
  }

  async function handleDelete(expense) {
    if (!window.confirm(`Delete "${expense.note || expense.category.name}"?`)) return
    try {
      await api.deleteExpense(token, expense.id)
      if (editing?.id === expense.id) setEditing(null)
      reload()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleExport() {
    setExporting(true)
    try {
      await api.exportCsv(token, filters)
    } catch (err) {
      setError(err.message)
    } finally {
      setExporting(false)
    }
  }

  const hasFilters = Object.values(filters).some(Boolean)

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="flex items-center justify-between bg-white px-6 py-4 shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">Expense Tracker</h1>
        <div className="flex items-center gap-4">
          <span className="hidden text-sm text-slate-600 sm:inline">{user?.email}</span>
          <button
            onClick={logout}
            className="rounded-lg border border-slate-300 px-3 py-1 text-sm hover:bg-slate-50"
          >
            Log out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 p-6">
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-4 py-3 text-red-700">
            {error}
          </p>
        )}

        <ExpenseFilters filters={filters} categories={data.categories} onChange={setFilters} />

        {filtersInvalid && (
          <p className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">
            The “From” date must be on or before the “To” date.
          </p>
        )}

        <SummaryCards summary={data.summary} filtered={hasFilters} />

        <div className="grid gap-6 lg:grid-cols-2">
          <CategoryChart data={data.byCategory} />
          <MonthlyChart data={data.monthly} />
        </div>

        <ExpenseForm
          key={editing?.id ?? 'new'}
          initial={editing}
          categories={data.categories}
          onSave={handleSave}
          onCancel={() => setEditing(null)}
        />

        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">
            {hasFilters ? 'Filtered expenses' : 'All expenses'}
          </h2>
          <button
            onClick={handleExport}
            disabled={exporting || data.expenses.length === 0}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm hover:bg-slate-50 disabled:opacity-50"
          >
            {exporting ? 'Exporting…' : 'Export CSV'}
          </button>
        </div>

        {loading ? (
          <div className="rounded-2xl bg-white p-8 text-center text-slate-500 shadow-sm">
            Loading…
          </div>
        ) : (
          <ExpenseList
            expenses={data.expenses}
            filtered={hasFilters}
            onEdit={(expense) => {
              setEditing(expense)
              window.scrollTo({ top: 0, behavior: 'smooth' })
            }}
            onDelete={handleDelete}
          />
        )}
      </main>
    </div>
  )
}
