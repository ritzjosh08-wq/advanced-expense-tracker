import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import AssistantPanel from '../components/AssistantPanel'
import BankPanel from '../components/BankPanel'
import BudgetAlerts from '../components/BudgetAlerts'
import BudgetsPanel from '../components/BudgetsPanel'
import CategoryPieChart from '../components/CategoryPieChart'
import CurrencySelect from '../components/CurrencySelect'
import ExpenseFilters from '../components/ExpenseFilters'
import ExpenseForm from '../components/ExpenseForm'
import ExpenseList from '../components/ExpenseList'
import ImportPanel from '../components/ImportPanel'
import Logo from '../components/Logo'
import { AnomaliesCard, ForecastCard, ModelReportCard, PersonaCard } from '../components/InsightCards'
import Modal from '../components/Modal'
import {
  AnomaliesDetail,
  CategoryDetail,
  ForecastDetail,
  ModelReportDetail,
  MonthlyDetail,
  PersonaDetail,
  SavingsDetail,
} from '../components/overview/Details'
import SavingsCard from '../components/SavingsCard'
import MonthlyLineChart from '../components/MonthlyLineChart'
import SummaryCards from '../components/SummaryCards'
import { buildCategoryColors } from '../utils/colors'
import { currentMonth } from '../utils/format'

const EMPTY_FILTERS = { category: '', start_date: '', end_date: '' }
const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'expenses', label: 'Expenses' },
  { id: 'budgets', label: 'Budgets' },
  { id: 'import', label: 'Import' },
  { id: 'ask', label: 'Ask' },
]
const DETAILS = {
  category: { title: 'Spending by category', subtitle: 'Totals, averages and the largest expenses in each category' },
  monthly: { title: 'Monthly spending', subtitle: 'Every month in the current filters' },
  forecast: { title: 'Next month forecast', subtitle: 'What your recent months suggest you’ll spend' },
  anomalies: { title: 'Unusual expenses', subtitle: 'Expenses much larger than usual for their category' },
  savings: { title: 'Savings plan', subtitle: 'How much you could put aside next month' },
  persona: { title: 'Your spending persona', subtitle: 'The spending pattern closest to yours' },
  model: { title: 'Category predictions', subtitle: 'How well the suggested categories match yours' },
}

export default function DashboardPage() {
  const { token, user, setUser, logout } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = TABS.some((t) => t.id === searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'overview'

  const [data, setData] = useState({
    expenses: [],
    summary: null,
    byCategory: [],
    allTimeByCategory: [],
    monthly: [],
    categories: [],
    budgetReport: null,
    alertsReport: null,
    forecast: null,
    anomalies: [],
    savings: null,
  })
  const [loading, setLoading] = useState(true)
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [budgetMonth, setBudgetMonth] = useState(currentMonth)
  const [reloadKey, setReloadKey] = useState(0)
  const [editing, setEditing] = useState(null)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)
  const [detail, setDetail] = useState(null)

  const filtersInvalid =
    filters.start_date && filters.end_date && filters.start_date > filters.end_date

  useEffect(() => {
    if (filtersInvalid) return
    let cancelled = false
    const thisMonth = currentMonth()

    Promise.all([
      api.listExpenses(token, filters),
      api.getSummary(token, filters),
      api.getByCategory(token, filters),
      api.getByCategory(token),
      api.getMonthly(token, filters),
      api.listCategories(),
      api.getBudgetStatus(token, budgetMonth),
      budgetMonth === thisMonth ? null : api.getBudgetStatus(token, thisMonth),
      api.getForecast(token),
      api.getAnomalies(token, 50),
      api.getSavings(token),
    ])
      .then(
        ([
          expenses,
          summary,
          byCategory,
          allTimeByCategory,
          monthly,
          categories,
          budgetReport,
          alertsReport,
          forecast,
          anomalies,
          savings,
        ]) => {
          if (cancelled) return
          setData({
            expenses,
            summary,
            byCategory,
            allTimeByCategory,
            monthly,
            categories,
            budgetReport,
            alertsReport: alertsReport ?? budgetReport,
            forecast,
            anomalies,
            savings,
          })
          setError('')
        },
      )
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
  }, [token, filters, filtersInvalid, budgetMonth, reloadKey, logout])

  // Persona and model report take a moment to compute, so they load separately and
  // never hold up the rest of the dashboard (the old values stay until new ones arrive).
  const [learned, setLearned] = useState({ persona: null, report: null })
  useEffect(() => {
    let cancelled = false
    Promise.all([api.getPersona(token), api.getModelReport(token)])
      .then(([persona, report]) => {
        if (!cancelled) setLearned({ persona, report })
      })
      .catch(() => {
        if (!cancelled) setLearned({ persona: null, report: null })
      })
    return () => {
      cancelled = true
    }
  }, [token, reloadKey])

  // Whether "Ask your data" is switched on (it needs an API key on the server).
  const [assistantStatus, setAssistantStatus] = useState(null)
  useEffect(() => {
    api
      .assistantStatus()
      .then(setAssistantStatus)
      .catch(() => setAssistantStatus({ enabled: false, hourly_limit: 0 }))
  }, [])
  const askAssistant = useCallback(
    (question, history) => api.ask(token, question, history),
    [token],
  )

  const reload = () => setReloadKey((key) => key + 1)
  const showTab = (id) => setSearchParams(id === 'overview' ? {} : { tab: id })
  const categoryColors = useMemo(
    () => buildCategoryColors(data.allTimeByCategory),
    [data.allTimeByCategory],
  )
  const suggestCategory = useCallback((note) => api.categorise(token, note), [token])
  const lookUpRate = useCallback((source, on) => api.getRate(token, source, on), [token])
  const baseCurrency = user?.base_currency ?? 'GBP'
  const [changingCurrency, setChangingCurrency] = useState(false)

  // Converts every expense, budget and the income; the dashboard then reloads.
  async function handleBaseCurrency(code) {
    setChangingCurrency(true)
    setError('')
    try {
      setUser(await api.updateMe(token, { base_currency: code }))
      reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setChangingCurrency(false)
    }
  }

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

  async function handleSaveBudget(category, amount) {
    await api.setBudget(token, category, amount)
    reload()
  }

  async function handleDeleteBudget(row) {
    if (!window.confirm(`Delete the ${row.category} budget?`)) return
    try {
      await api.deleteBudget(token, row.budget_id)
      reload()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleImport(file, currency) {
    const result = await api.importFile(token, file, { currency })
    reload()
    return result
  }

  const bankStatus = useCallback(() => api.bankingStatus(token), [token])
  async function handleBankSync() {
    const result = await api.bankSync(token)
    if (result.imported > 0) reload()
    return result
  }

  async function handleSaveIncome(income) {
    setUser(await api.updateMe(token, { monthly_income: income }))
    reload()
  }

  const hasFilters = Object.values(filters).some(Boolean)

  const filterBar = (
    <>
      <ExpenseFilters filters={filters} categories={data.categories} onChange={setFilters} />
      {filtersInvalid && (
        <p className="rounded-lg border border-amber-500/30 bg-[#2a1f12]/85 px-4 py-3 text-sm text-amber-300 backdrop-blur-xl">
          The “From” date must be on or before the “To” date.
        </p>
      )}
    </>
  )

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <h1>
            <Logo size={34} />
          </h1>
          <div className="flex items-center gap-4">
            <span className="hidden text-right text-sm sm:block">
              {user?.first_name && (
                <span className="block font-medium text-fg">
                  {[user.title, user.first_name, user.last_name].filter(Boolean).join(' ')}
                </span>
              )}
              <span className="block text-fg-subtle">{user?.email}</span>
            </span>
            <label className="flex items-center gap-2 text-sm text-fg-subtle">
              <span className="hidden md:inline">Show amounts in</span>
              <CurrencySelect
                value={baseCurrency}
                onChange={handleBaseCurrency}
                disabled={changingCurrency || !user}
                aria-label="Currency for totals, charts and budgets"
                title="Currency for totals, charts and budgets"
                className="w-20 rounded-lg border border-line-strong bg-surface-2 px-2 py-1 text-fg"
              />
            </label>
            <button
              onClick={logout}
              className="rounded-lg border border-line-strong px-3 py-1 text-sm hover:bg-surface-2"
            >
              Log out
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-4" aria-label="Sections">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => showTab(t.id)}
              aria-current={tab === t.id ? 'page' : undefined}
              className={`border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap ${
                tab === t.id
                  ? 'border-accent text-fg'
                  : 'border-transparent text-fg-subtle hover:text-fg'
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 p-6">
        {error && (
          <p role="alert" className="rounded-lg border border-red-500/30 bg-[#2a0f2c]/85 px-4 py-3 text-red-300 backdrop-blur-xl">
            {error}
          </p>
        )}

        <BudgetAlerts
          report={data.alertsReport}
          onManage={tab === 'budgets' ? null : () => showTab('budgets')}
        />

        {tab === 'overview' && (
          <div className="stagger space-y-6">
            {filterBar}
            <SummaryCards summary={data.summary} filtered={hasFilters} />
            <SavingsCard
              plan={data.savings}
              onSaveIncome={handleSaveIncome}
              onExpand={() => setDetail('savings')}
            />
            <div className="grid gap-6 lg:grid-cols-2">
              <CategoryPieChart
                data={data.byCategory}
                colors={categoryColors}
                onExpand={() => setDetail('category')}
              />
              <MonthlyLineChart data={data.monthly} onExpand={() => setDetail('monthly')} />
              <ForecastCard forecast={data.forecast} onExpand={() => setDetail('forecast')} />
              <AnomaliesCard anomalies={data.anomalies} onExpand={() => setDetail('anomalies')} />
              <PersonaCard persona={learned.persona} onExpand={() => setDetail('persona')} />
              <ModelReportCard report={learned.report} onExpand={() => setDetail('model')} />
            </div>
          </div>
        )}

        {tab === 'expenses' && (
          <>
            <ExpenseForm
              key={editing?.id ?? 'new'}
              initial={editing}
              categories={data.categories}
              onSave={handleSave}
              baseCurrency={baseCurrency}
              onCancel={() => setEditing(null)}
              onSuggest={suggestCategory}
              onRate={lookUpRate}
            />
            {filterBar}
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-fg">
                {hasFilters ? 'Filtered expenses' : 'All expenses'}
              </h2>
              <button
                onClick={handleExport}
                disabled={exporting || data.expenses.length === 0}
                className="rounded-lg border border-line-strong bg-surface-2/60 px-4 py-2 text-sm hover:bg-surface-2 disabled:opacity-50"
              >
                {exporting ? 'Exporting…' : 'Export CSV'}
              </button>
            </div>
            {loading ? (
              <div className="glass rounded-2xl p-8 text-center text-fg-subtle">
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
          </>
        )}

        {tab === 'budgets' && (
          <BudgetsPanel
            report={data.budgetReport}
            month={budgetMonth}
            onMonthChange={setBudgetMonth}
            categories={data.categories}
            onSave={handleSaveBudget}
            onDelete={handleDeleteBudget}
          />
        )}

        {tab === 'import' && (
          <BankPanel
            colors={categoryColors}
            onStatus={bankStatus}
            onConnect={() => api.bankConnect(token)}
            onLinked={(publicToken, institution) => api.bankLink(token, publicToken, institution)}
            onSync={handleBankSync}
            onDisconnect={(id) => api.bankDisconnect(token, id)}
          />
        )}
        {tab === 'import' && (
          <ImportPanel
            onPreview={(file, currency) => api.importFile(token, file, { dryRun: true, currency })}
            baseCurrency={baseCurrency}
            colors={categoryColors}
            onImport={handleImport}
          />
        )}
        {tab === 'ask' && <AssistantPanel status={assistantStatus} onAsk={askAssistant} />}
      </main>

      <Modal
        open={detail !== null}
        title={DETAILS[detail]?.title}
        subtitle={DETAILS[detail]?.subtitle}
        onClose={() => setDetail(null)}
      >
        {detail === 'category' && (
          <CategoryDetail byCategory={data.byCategory} colors={categoryColors} expenses={data.expenses} />
        )}
        {detail === 'monthly' && <MonthlyDetail monthly={data.monthly} />}
        {detail === 'forecast' && <ForecastDetail forecast={data.forecast} />}
        {detail === 'anomalies' && <AnomaliesDetail anomalies={data.anomalies} />}
        {detail === 'persona' && <PersonaDetail persona={learned.persona} />}
        {detail === 'model' && <ModelReportDetail report={learned.report} />}
        {detail === 'savings' && (
          <SavingsDetail plan={data.savings} occupation={user?.occupation} onSaveIncome={handleSaveIncome} />
        )}
      </Modal>
    </div>
  )
}
