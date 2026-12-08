import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { AuthContext } from './auth'

const TOKEN_KEY = 'expense-tracker-token'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState(null)

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
  }, [])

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
  }, [token, logout])

  const value = useMemo(
    () => ({ token, user, setUser, login, loginDemo, logout }),
    [token, user, login, loginDemo, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
