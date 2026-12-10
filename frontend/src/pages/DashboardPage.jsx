import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import BudgetAlerts from '../components/BudgetAlerts'
import BudgetsPanel from '../components/BudgetsPanel'
import CurrencySelect from '../components/CurrencySelect'
import ExpenseFilters from '../components/ExpenseFilters'
import ExpenseForm from '../components/ExpenseForm'
import ExpenseList from '../components/ExpenseList'
import ExpectedSettings from '../components/ExpectedSettings'
import Logo from '../components/Logo'
import ThemeToggle from '../components/ThemeToggle'
import { AnomaliesCard, ForecastCard, PersonaCard } from '../components/InsightCards'
import Modal from '../components/Modal'
import NetWorthCard from '../components/NetWorthCard'
import SavingsCard from '../components/SavingsCard'
import { CardSkeleton, OverviewSkeleton } from '../components/Skeleton'
import SummaryCards from '../components/SummaryCards'
import Toast from '../components/Toast'
import { dashboardQuery, EMPTY_FILTERS } from '../queries'
import { buildCategoryColors } from '../utils/colors'
import { coveredBy, scopeText } from '../utils/expected'
import { currentMonth } from '../utils/format'

// Code that isn't needed for the first view loads on demand: the chart library, Markets,
// the import and bank panels (with the reveal animation), the assistant and the detail views.
const named = (load, name) => lazy(() => load().then((m) => ({ default: m[name] })))
const CategoryPieChart = lazy(() => import('../components/CategoryPieChart'))
const MonthlyLineChart = lazy(() => import('../components/MonthlyLineChart'))
const MarketsPanel = lazy(() => import('../components/markets/MarketsPanel'))
const ImportPanel = lazy(() => import('../components/ImportPanel'))
const BankPanel = lazy(() => import('../components/BankPanel'))
const AssistantPanel = lazy(() => import('../components/AssistantPanel'))
const loadDetails = () => import('../components/overview/Details')
const AnomaliesDetail = named(loadDetails, 'AnomaliesDetail')
const CategoryDetail = named(loadDetails, 'CategoryDetail')
const ForecastDetail = named(loadDetails, 'ForecastDetail')
const MonthlyDetail = named(loadDetails, 'MonthlyDetail')
const PersonaDetail = named(loadDetails, 'PersonaDetail')
const SavingsDetail = named(loadDetails, 'SavingsDetail')

const panelFallback = <CardSkeleton lines={4} />

// TEMPORARY (testing): shows the Reset data button. Set VITE_ENABLE_DATA_RESET=true in frontend/.env
const DATA_RESET_ENABLED = import.meta.env.VITE_ENABLE_DATA_RESET === 'true'
const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'expenses', label: 'Expenses' },
  { id: 'budgets', label: 'Budgets' },
  { id: 'markets', label: 'Markets' },
  { id: 'import', label: 'Import' },
  { id: 'ask', label: 'Ask' },
]
const DETAILS = {
  category: { title: 'Spending by category', subtitle: 'Totals, averages and the largest expenses in each category' },
  monthly: { title: 'Monthly spending', subtitle: 'Every month in the current filters' },
  forecast: { title: 'Next month forecast', subtitle: 'What your recent months suggest you’ll spend' },
  anomalies: { title: 'Unusual expenses', subtitle: 'Unplanned spending well above your usual for that merchant or category' },
  savings: { title: 'Savings plan', subtitle: 'How much you could put aside next month' },
  persona: { title: 'Your spending persona', subtitle: 'The spending pattern closest to yours' },
}

export default function DashboardPage() {
  const { token, user, setUser, logout } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = TABS.some((t) => t.id === searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'overview'

  const queryClient = useQueryClient()
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [budgetMonth, setBudgetMonth] = useState(currentMonth)
  const [editing, setEditing] = useState(null)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)
  const [detail, setDetail] = useState(null)

  const filtersInvalid =
    filters.start_date && filters.end_date && filters.start_date > filters.end_date

  // One request for everything the first view needs. While filters change, the previous
  // answer stays on screen until the new one arrives.
  const dashboard = useQuery({
    ...dashboardQuery(token, filters, budgetMonth),
    enabled: !filtersInvalid,
    placeholderData: keepPreviousData,
  })
  const loading = dashboard.isPending
  const data = useMemo(() => {
    const d = dashboard.data
    return {
      expenses: d?.expenses ?? [],
      summary: d?.summary ?? null,
      byCategory: d?.by_category ?? [],
      allTimeByCategory: d?.all_time_by_category ?? [],
      monthly: d?.monthly ?? [],
      categories: d?.categories ?? [],
      budgetReport: d?.budget_report ?? null,
      alertsReport: d?.alerts_report ?? null,
      forecast: d?.forecast ?? null,
      savings: d?.savings ?? null,
    }
  }, [dashboard.data])

  // The model results load on their own, so they never hold up the rest of the page.
  const anomalies = useQuery({ queryKey: ['anomalies'], queryFn: () => api.getAnomalies(token, 50) })
  const persona = useQuery({ queryKey: ['persona'], queryFn: () => api.getPersona(token) })
  // Market data (the Net worth card) waits for the main data, then loads independently.
  const portfolio = useQuery({
    queryKey: ['portfolio'],
    queryFn: () => api.portfolio(token),
    enabled: dashboard.isSuccess,
  })
  // Whether "Ask your data" is switched on (it needs an API key on the server).
  const assistant = useQuery({
    queryKey: ['assistant-status'],
    queryFn: api.assistantStatus,
    staleTime: Infinity,
    enabled: tab === 'ask',
  })
  const assistantStatus = assistant.isError ? { enabled: false, hourly_limit: 0 } : (assistant.data ?? null)

  useEffect(() => {
    if (dashboard.error?.status === 401) logout()
  }, [dashboard.error, logout])
  const loadError = dashboard.error && dashboard.error.status !== 401 ? dashboard.error.message : ''

  const askAssistant = useCallback(
    (question, history) => api.ask(token, question, history),
    [token],
  )

  // After any change: refetch what is on screen, mark the rest out of date.
  const reload = () => queryClient.invalidateQueries({ predicate: (q) => q.queryKey[0] !== 'assistant-status' })
  const refreshPortfolio = () => queryClient.invalidateQueries({ queryKey: ['portfolio'] })
  const showTab = (id) => setSearchParams(id === 'overview' ? {} : { tab: id })
  const categoryColors = useMemo(
    () => buildCategoryColors(data.allTimeByCategory),
    [data.allTimeByCategory],
  )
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

  async function handleImport(file, currency, categories) {
    const result = await api.importFile(token, file, { currency, categories })
    reload()
    return result
  }

  const bankStatus = useCallback(() => api.bankingStatus(token), [token])
  async function handleBankSync() {
    const result = await api.bankSync(token)
    if (result.imported > 0) reload()
    return result
  }

  // "This is expected": hide the covered unusual expenses at once, then save. On failure
  // the list comes back; on success an Undo toast offers to reverse exactly that change.
  const [toast, setToast] = useState(null)
  const dismissToast = useCallback(() => setToast(null), [])

  async function handleUnexpected(expense, scope = 'all') {
    if (
      scope === 'all' &&
      expense.expected_scope !== 'this' &&
      !window.confirm(`This removes the rule “${scopeText(expense.expected_scope, expense)}”. Continue?`)
    ) {
      return
    }
    try {
      await api.unmarkExpected(token, expense.id, scope)
      reload()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleExpected(expense, scope, label) {
    const before = queryClient.getQueryData(['anomalies'])
    await queryClient.cancelQueries({ queryKey: ['anomalies'] })
    queryClient.setQueryData(['anomalies'], (items) =>
      items?.filter((item) => !coveredBy(expense, scope, item.expense)),
    )
    try {
      await api.markExpected(token, expense.id, scope, label)
      setToast({
        message: scope === 'this' ? 'Marked as expected.' : `${scopeText(scope, expense)}: marked as expected.`,
        action: { label: 'Undo', run: () => handleUnexpected(expense, scope) },
      })
      reload()
    } catch (err) {
      queryClient.setQueryData(['anomalies'], before)
      setError(err.message)
    }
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
        <p className="rounded-lg border border-warning/30 bg-surface px-4 py-3 text-sm text-warning">
          “From” must be on or before “To”.
        </p>
      )}
    </>
  )

  // TEMPORARY (testing): wipe every expense, budget, trade, watchlist item and bank link.
  async function handleResetData() {
    const answer = window.prompt('Testing only. Type DELETE to remove ALL your data:')
    if (answer !== 'DELETE') return
    try {
      await api.resetMyData(token)
      window.location.reload()
    } catch (err) {
      window.alert(err.status === 404 ? 'Data reset is switched off on the server.' : err.message)
    }
  }

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/95">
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
              <span className="sr-only">Base currency</span>
              <CurrencySelect
                value={baseCurrency}
                onChange={handleBaseCurrency}
                disabled={changingCurrency || !user}
                aria-label="Currency for totals, charts and budgets"
                title="Currency for totals, charts and budgets"
                className="w-20 rounded-lg border border-line-strong bg-surface-2 px-2 py-1 text-fg"
              />
            </label>
            <ThemeToggle />
            {DATA_RESET_ENABLED && (
              <button
                type="button"
                onClick={handleResetData}
                className="rounded-lg border border-negative/50 px-3 py-1 text-sm text-negative hover:bg-negative/10"
                title="Testing only: delete all your data"
              >
                Reset data
              </button>
            )}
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
        {(error || loadError) && (
          <p role="alert" className="rounded-lg border border-negative/30 bg-surface px-4 py-3 text-negative">
            {error || loadError}
          </p>
        )}

        <BudgetAlerts
          report={data.alertsReport}
          onManage={tab === 'budgets' ? null : () => showTab('budgets')}
        />

        {tab === 'overview' && (
          loading ? <OverviewSkeleton /> : (
          <div className="stagger space-y-6">
            {filterBar}
            <SummaryCards summary={data.summary} filtered={hasFilters} />
            <SavingsCard
              plan={data.savings}
              onSaveIncome={handleSaveIncome}
              onExpand={() => setDetail('savings')}
            />
            <div className="grid gap-6 lg:grid-cols-2">
              <Suspense fallback={<CardSkeleton tall lines={2} />}>
                <CategoryPieChart
                  data={data.byCategory}
                  colors={categoryColors}
                  onExpand={() => setDetail('category')}
                />
              </Suspense>
              <Suspense fallback={<CardSkeleton tall lines={1} />}>
                <MonthlyLineChart data={data.monthly} onExpand={() => setDetail('monthly')} />
              </Suspense>
              <ForecastCard forecast={data.forecast} onExpand={() => setDetail('forecast')} />
              <AnomaliesCard
                anomalies={anomalies.data ?? []}
                onExpand={() => setDetail('anomalies')}
                onExpected={handleExpected}
              />
              <PersonaCard persona={persona.data ?? null} onExpand={() => setDetail('persona')} />
              <NetWorthCard portfolio={portfolio.data ?? null} onOpen={() => showTab('markets')} />
            </div>
          </div>
          )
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
              <CardSkeleton lines={6} />
            ) : (
              <ExpenseList
                expenses={data.expenses}
                filtered={hasFilters}
                onEdit={(expense) => {
                  setEditing(expense)
                  window.scrollTo({ top: 0, behavior: 'smooth' })
                }}
                onDelete={handleDelete}
                onExpected={handleExpected}
                onUnexpected={handleUnexpected}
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
        {tab === 'budgets' && <ExpectedSettings token={token} categories={data.categories} />}

        {tab === 'markets' && (
          <Suspense fallback={panelFallback}>
            <MarketsPanel token={token} onPortfolioChange={refreshPortfolio} />
          </Suspense>
        )}

        {tab === 'import' && (
          <Suspense fallback={panelFallback}>
          <BankPanel
            colors={categoryColors}
            onStatus={bankStatus}
            onConnect={() => api.bankConnect(token)}
            onLinked={(publicToken, institution) => api.bankLink(token, publicToken, institution)}
            onSync={handleBankSync}
            onDisconnect={(id) => api.bankDisconnect(token, id)}
          />
          <ImportPanel
            onPreview={(file, currency) => api.importFile(token, file, { dryRun: true, currency })}
            baseCurrency={baseCurrency}
            colors={categoryColors}
            categories={data.categories}
            onImport={handleImport}
          />
          </Suspense>
        )}
        {tab === 'ask' && (
          <Suspense fallback={panelFallback}>
            <AssistantPanel status={assistantStatus} onAsk={askAssistant} />
          </Suspense>
        )}
      </main>

      <Modal
        open={detail !== null}
        title={DETAILS[detail]?.title}
        subtitle={DETAILS[detail]?.subtitle}
        onClose={() => setDetail(null)}
      >
        <Suspense fallback={<CardSkeleton tall lines={3} />}>
        {detail === 'category' && (
          <CategoryDetail byCategory={data.byCategory} colors={categoryColors} expenses={data.expenses} />
        )}
        {detail === 'monthly' && <MonthlyDetail monthly={data.monthly} />}
        {detail === 'forecast' && <ForecastDetail forecast={data.forecast} />}
        {detail === 'anomalies' && <AnomaliesDetail anomalies={anomalies.data ?? []} onExpected={handleExpected} />}
        {detail === 'persona' && <PersonaDetail persona={persona.data ?? null} />}
        {detail === 'savings' && (
          <SavingsDetail plan={data.savings} onSaveIncome={handleSaveIncome} />
        )}
        </Suspense>
      </Modal>
      <Toast toast={toast} onDismiss={dismissToast} />
    </div>
  )
}
