import { createContext , useContext, useEffect, useState } from 'react'
import {api} from './api'

const AuthContext = createContext(null)
const TOKEN_KEY = 'expense-tracker-token'

export function AuthProvider({children}) {
    const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
    const [user, setUser] = useState(null)

    useEffect(() => {
        if (!token) return
        api.getMe(token).then(setUser).catch(logout)
    }, [token])

    async function login(email,password) {
        const data = await api.login(email, password)
        localStorage.setItem(TOKEN_KEY, data.access_token)
        setToken(data.access_token)
    }

    function logout() {
        localStorage.removeItem(TOKEN_KEY)
        setToken(null)
        setUser(null)
    }

    return (
        <AuthContext.Provider value={{token, user, login, logout }}>
            {children}
        </AuthContext.Provider>
    )
}

export function useAuth() {
    return useContext(AuthContext)
}
