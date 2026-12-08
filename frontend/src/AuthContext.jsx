import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { setDisplayCurrency } from './utils/format'
import { AuthContext } from './auth'

const TOKEN_KEY = 'expense-tracker-token'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUserState] = useState(null)

  // Money is shown in the user's base currency everywhere.
  const setUser = useCallback((me) => {
    setDisplayCurrency(me?.base_currency)
    setUserState(me)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
  }, [setUser])

  const startSession = useCallback((data) => {
    localStorage.setItem(TOKEN_KEY, data.access_token)
    setToken(data.access_token)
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
      .catch(() => {
        if (!cancelled) logout()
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
