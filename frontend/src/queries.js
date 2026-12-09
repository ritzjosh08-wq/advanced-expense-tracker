import { api } from './api'
import { currentMonth } from './utils/format'

export const EMPTY_FILTERS = { category: '', start_date: '', end_date: '' }

// The dashboard's first request; shared by the page and the prefetch after login.
export function dashboardQuery(token, filters = EMPTY_FILTERS, month = currentMonth()) {
  return {
    queryKey: ['dashboard', filters, month],
    queryFn: () => api.dashboard(token, { ...filters, month }),
  }
}

export const loadDashboardPage = () => import('./pages/DashboardPage')
