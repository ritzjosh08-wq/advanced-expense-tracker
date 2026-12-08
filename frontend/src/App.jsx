import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import Aurora from './components/Aurora'
import ProtectedRoute from './components/ProtectedRoute'
import BankCallbackPage from './pages/BankCallbackPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ResetPasswordPage from './pages/ResetPasswordPage'

// The dashboard (with the chart library) loads as its own file, so the login page stays light.
const DashboardPage = lazy(() => import('./pages/DashboardPage'))

export default function App() {
  return (
    <>
      <Aurora />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route
          path="/bank/callback"
          element={
            <ProtectedRoute>
              <BankCallbackPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Suspense fallback={<p className="p-10 text-center text-fg">Loading your dashboard…</p>}>
                <DashboardPage />
              </Suspense>
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}