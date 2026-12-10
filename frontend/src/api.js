import { trackRequest } from './utils/serverStatus'

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, message, cause) {
    super(message, cause ? { cause } : undefined)
    this.status = status
  }
}

async function request(path, { method = 'GET', body, token, form = false } = {}) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`

  let requestBody
  if (body instanceof FormData) {
    requestBody = body // the browser sets the multipart Content-Type itself
  } else if (form) {
    requestBody = new URLSearchParams(body)
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    requestBody = JSON.stringify(body)
  }

  const done = trackRequest()
  let response
  try {
    response = await fetch(`${API_URL}${path}`, { method, headers, body: requestBody })
  } catch (error) {
    done(false)
    throw new ApiError(0, 'Can’t reach the server. Check your connection and try again.', error)
  }
  done(true)

  if (response.status === 204) return null

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(data))
  }
  return data
}

function errorMessage(data) {
  const detail = data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((error) => error.msg).join(', ')
  return 'Something went wrong. Please try again.'
}

function withQuery(path, filters = {}) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.append(key, value)
  }
  const query = params.toString()
  return query ? `${path}?${query}` : path
}

export const api = {
  // profile: { title, first_name, last_name, occupation, email, password }
  register: (profile) => request('/auth/register', { method: 'POST', body: profile }),

  forgotPassword: (email) =>
    request('/auth/forgot-password', { method: 'POST', body: { email } }),

  resetPassword: (token, password) =>
    request('/auth/reset-password', { method: 'POST', body: { token, password } }),

  login: (email, password) =>
    request('/auth/login', {
      method: 'POST',
      body: { username: email, password },
      form: true,
    }),

  getDemoStatus: () => request('/auth/demo'),

  demoLogin: () => request('/auth/demo', { method: 'POST' }),

  getMe: (token) => request('/auth/me', { token }),

  // Everything the dashboard shows first, in one request. filters: {category, start_date, end_date, month}
  dashboard: (token, filters) => request(withQuery('/dashboard', filters), { token }),

  updateMe: (token, changes) => request('/auth/me', { method: 'PATCH', body: changes, token }),

  listCategories: () => request('/categories'),
  // {category: emoji or "lucide:<name>"} for categories the user gave their own icon.
  categoryIcons: (token) => request('/categories/icons', { token }),
  setCategoryIcon: (token, name, icon) =>
    request(`/categories/${encodeURIComponent(name)}/icon`, { method: 'PUT', token, body: { icon } }),

  listExpenses: (token, filters) => request(withQuery('/expenses', filters), { token }),

  createExpense: (token, expense) =>
    request('/expenses', { method: 'POST', body: expense, token }),

  updateExpense: (token, id, changes) =>
    request(`/expenses/${id}`, { method: 'PATCH', body: changes, token }),

  deleteExpense: (token, id) =>
    request(`/expenses/${id}`, { method: 'DELETE', token }),

  getSummary: (token, filters) => request(withQuery('/stats/summary', filters), { token }),

  getByCategory: (token, filters) =>
    request(withQuery('/stats/by-category', filters), { token }),

  getMonthly: (token, filters) => request(withQuery('/stats/monthly', filters), { token }),

  // currency: the file's currency when it isn't found in the file (optional).
  // categories: { rowNumber: 'Category' } chosen in the preview.
  importFile: (token, file, { dryRun = false, currency, categories } = {}) => {
    const body = new FormData()
    body.append('file', file)
    if (categories && Object.keys(categories).length > 0) {
      body.append('categories', JSON.stringify(categories))
    }
    const path = withQuery('/expenses/import', { dry_run: String(dryRun), currency })
    return request(path, { method: 'POST', body, token })
  },

  listCurrencies: () => request('/currencies'),

  // How many units of the user's base currency one unit of `source` bought on the day.
  getRate: (token, source, on) => request(withQuery('/currencies/rate', { source, on }), { token }),

  listBudgets: (token) => request('/budgets', { token }),

  setBudget: (token, category, amount) =>
    request('/budgets', { method: 'PUT', body: { category, amount }, token }),

  deleteBudget: (token, id) => request(`/budgets/${id}`, { method: 'DELETE', token }),

  getBudgetStatus: (token, month) => request(withQuery('/budgets/status', { month }), { token }),

  getForecast: (token) => request('/ml/forecast', { token }),

  getAnomalies: (token, limit = 10) => request(withQuery('/ml/anomalies', { limit }), { token }),

  getSavings: (token) => request('/ml/savings', { token }),

  // "This is expected": scope is 'this', 'merchant' or 'category' ('all' to undo everything).
  markExpected: (token, id, scope, label) =>
    request(`/expenses/${id}/expected`, { method: 'POST', token, body: { scope, label: label || null } }),
  unmarkExpected: (token, id, scope = 'all') =>
    request(withQuery(`/expenses/${id}/expected`, { scope }), { method: 'DELETE', token }),
  getExpectedRules: (token) => request('/insights/expected-rules', { token }),
  updateExpectedRules: (token, changes) =>
    request('/insights/expected-rules', { method: 'PUT', token, body: changes }),

  getPersona: (token) => request('/ml/persona', { token }),

  assistantStatus: () => request('/assistant/status'),

  ask: (token, question, history) =>
    request('/assistant/ask', { method: 'POST', token, body: { question, history } }),

  bankingStatus: (token) => request('/banking/status', { token }),

  bankConnect: (token) => request('/banking/connect', { method: 'POST', token }),

  bankLink: (token, publicToken, institution) =>
    request('/banking/link', {
      method: 'POST',
      token,
      body: { public_token: publicToken, institution },
    }),

  bankSync: (token) => request('/banking/sync', { method: 'POST', token }),

  bankDisconnect: (token, id) =>
    request(`/banking/connections/${id}`, { method: 'DELETE', token }),

  // Markets
  marketStatus: (token) => request('/market/status', { token }),
  marketIndices: (token) => request('/market/indices', { token }),
  marketSearch: (token, q) => request(withQuery('/market/search', { q }), { token }),
  marketQuote: (token, symbol) => request(`/market/quote/${encodeURIComponent(symbol)}`, { token }),
  marketHistory: (token, symbol, range, background = false) =>
    request(withQuery(`/market/history/${encodeURIComponent(symbol)}`, { range, background: background || '' }), {
      token,
    }),
  watchlist: (token) => request('/market/watchlist', { token }),
  watch: (token, symbol, name) =>
    request('/market/watchlist', { method: 'POST', token, body: { symbol, name } }),
  unwatch: (token, symbol) =>
    request(`/market/watchlist/${encodeURIComponent(symbol)}`, { method: 'DELETE', token }),
  trades: (token) => request('/market/trades', { token }),
  addTrade: (token, trade) => request('/market/trades', { method: 'POST', token, body: trade }),
  deleteTrade: (token, id) => request(`/market/trades/${id}`, { method: 'DELETE', token }),
  portfolio: (token) => request('/market/portfolio', { token }),

  // TEMPORARY (testing): deletes all of the user's data. Needs ALLOW_DATA_RESET=true on the API.
  resetMyData: (token) => request('/auth/me/data', { method: 'DELETE', token }),

  // Downloads the filtered expenses as a CSV file via a temporary object URL.
  exportCsv: async (token, filters) => {
    const response = await fetch(`${API_URL}${withQuery('/expenses/export', filters)}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!response.ok) {
      const data = await response.json().catch(() => null)
      throw new ApiError(response.status, errorMessage(data))
    }
    const disposition = response.headers.get('Content-Disposition') ?? ''
    const filename = disposition.match(/filename="(.+)"/)?.[1] ?? 'expenses.csv'

    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  },
}