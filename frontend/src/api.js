const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

async function request(path, { method = 'GET', body, token, form = false } = {}) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`

  let requestBody
  if (form) {
    requestBody = new URLSearchParams(body)
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    requestBody = JSON.stringify(body)
  }

  const response = await fetch(`${API_URL}${path}`, { method, headers, body: requestBody })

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
  register: (email, password) =>
    request('/auth/register', { method: 'POST', body: { email, password } }),

  login: (email, password) =>
    request('/auth/login', {
      method: 'POST',
      body: { username: email, password },
      form: true,
    }),

  getMe: (token) => request('/auth/me', { token }),

  listCategories: () => request('/categories'),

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