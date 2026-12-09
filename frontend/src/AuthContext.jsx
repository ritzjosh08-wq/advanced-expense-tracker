import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { AuthContext } from './auth'
import { dashboardQuery, loadDashboardPage } from './queries'
import { queryClient } from './queryClient'
import { setDisplayCurrency } from './utils/format'

const TOKEN_KEY = 'expense-tracker-token'
// The signed-in user is kept too, so a reload renders at once while /auth/me revalidates.
const USER_KEY = 'expense-tracker-user'

function savedUser() {
  try {
    const user = JSON.parse(localStorage.getItem(USER_KEY))
    if (user) setDisplayCurrency(user.base_currency)
    return user
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUserState] = useState(() => (localStorage.getItem(TOKEN_KEY) ? savedUser() : null))

  // Money is shown in the user's base currency everywhere.
  const setUser = useCallback((me) => {
    setDisplayCurrency(me?.base_currency)
    setUserState(me)
    if (me) localStorage.setItem(USER_KEY, JSON.stringify(me))
    else localStorage.removeItem(USER_KEY)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
    queryClient.clear() // nothing of this account stays in memory
  }, [setUser])

  // Start loading the dashboard's code and data while the page changes over.
  const startSession = useCallback((data) => {
    queryClient.clear()
    localStorage.setItem(TOKEN_KEY, data.access_token)
    setToken(data.access_token)
    loadDashboardPage()
    queryClient.prefetchQuery(dashboardQuery(data.access_token))
  }, [])

  const login = useCallback(
    async (email, password) => startSession(await api.login(email, password)),
    [startSession],
  )

  const loginDemo = useCallback(async () => startSession(await api.demoLogin()), [startSession])

  useEffect(() => {
    if (!token) return
    let cancelled = false
    api
      .getMe(token)
      .then((me) => {
        if (!cancelled) setUser(me)
      })
      .catch((error) => {
        // Signed out only when the token is refused, not when the server is unreachable.
        if (!cancelled && error.status === 401) logout()
      })
    return () => {
      cancelled = true
    }
  }, [token, logout, setUser])

  const value = useMemo(
    () => ({ token, user, setUser, login, loginDemo, logout }),
    [token, user, setUser, login, loginDemo, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
